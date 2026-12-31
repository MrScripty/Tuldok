"""Measure direct or sharded SafeTensors comparisons in a fresh Linux process, using synthetic known values."""
import argparse
from importlib import metadata
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tuldok_project import inside, inside_weights  # noqa: E402


def write_model(path, dtype, sizes, pattern, first=0):
    # Each pattern value is exactly representable in all three formats.
    word = {'BF16': '<f', 'F16': '<e', 'F32': '<f'}[dtype]
    raw = b''.join(struct.pack(word, value)[2 if dtype == 'BF16' else 0:] for value in pattern)
    header, offset = {}, 0
    for index, size in enumerate(sizes, first):
        end = offset + size * len(raw) // len(pattern)
        header[f'block.{index}.weight'] = dict(dtype=dtype, shape=[size], data_offsets=[offset, end])
        offset = end
    data = json.dumps(header).encode()
    data += b' ' * (-len(data) % 8)
    with path.open('wb') as handle:
        handle.write(struct.pack('<Q', len(data)))
        handle.write(data)
        repeats = sum(sizes) // len(pattern)
        while repeats:
            count = min(65536, repeats)
            handle.write(raw * count)
            repeats -= count


def model(root, name, shards, dtype, sizes, pattern):
    if not shards:
        write_model(root / f'{name}.safetensors', dtype, sizes, pattern)
        return
    mapping = {}
    for i in range(shards):
        first, end = i * len(sizes) // shards, (i + 1) * len(sizes) // shards
        part = f'{name}-{i + 1:05d}-of-{shards:05d}.safetensors'
        write_model(root / part, dtype, sizes[first:end], pattern, first)
        for n in range(first, end):
            mapping[f'block.{n}.weight'] = part
    (root / f'{name}.safetensors.index.json').write_text(json.dumps({'weight_map': mapping}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dtype', choices=['BF16', 'F16', 'F32'], required=True)
    parser.add_argument('--parameters', type=int, choices=[20_029_440, 100_000_000, 150_000_000, 1_000_000_000],
                        default=20_029_440)
    parser.add_argument('--shards', type=int, choices=range(0, 77), default=0, metavar='N',
                        help='Split left into N files and right into N+1. Zero selects direct files.')
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--sample-per-tensor', type=int)
    scope.add_argument('--scan', choices=('python', 'numpy'), help='Use the explicit local full scan.')
    parser.add_argument('--identical', action='store_true', help='Write the same tensor values on both sides.')
    parser.add_argument('--runs', type=int, default=1)
    parser.add_argument('--fixture', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    cap = args.sample_per_tensor
    if cap is not None and (cap <= 0 or cap % 64):
        parser.error('The four-value oracle needs complete cycles in every block. Use a positive multiple of 64.')
    if args.runs < 1:
        parser.error('Use at least one run.')
    left, right = (1, -2, 0.5, 4), (0.5, -2, 1, 3)
    if args.identical:
        right = left
    each = args.parameters // 77 // 4 * 4
    sizes = [each] * 76 + [args.parameters - 76 * each]
    compared = sum(min(size, cap) if cap else size for size in sizes)
    if not args.scan and compared > inside_weights.STREAM_VALUES // 2:
        parser.error('Use --scan or request a sample within the interactive read limit.')
    expected = math.sqrt(sum((x - y) ** 2 for x, y in zip(left, right)) * (compared // 4))
    if args.fixture is None:
        with tempfile.TemporaryDirectory() as root:
            model(Path(root), 'a', args.shards, args.dtype, sizes, left)
            model(Path(root), 'b', args.shards + 1 if args.shards else 0, args.dtype, sizes, right)
            for _ in range(args.runs):
                subprocess.run([sys.executable, *sys.argv, '--fixture', root], check=True)
        return
    product = inside.Product('cpu-check', args.fixture)
    suffix = '.safetensors.index.json' if args.shards else '.safetensors'
    start = time.perf_counter()
    pair = dict(path='a' + suffix, other=product, other_path='b' + suffix)
    if args.scan:
        result = inside_weights.scan_weights(product, **pair, engine=args.scan)
    else:
        result = inside_weights.weights_compare(product, **pair, sample_per_tensor=cap)
    elapsed = time.perf_counter() - start
    status = Path('/proc/self/status').read_text().splitlines()
    peak = next(int(line.split()[1]) for line in status if line.startswith('VmHWM:')) / 1024
    measured = result['total']['difference_norm']
    cover = result['coverage']
    print(json.dumps(dict(dtype=args.dtype, identical=args.identical, tensors=len(result['tensors']),
                          unread=len(result['unread']), norm=result['total']['norm'],
                          engine=result.get('engine', 'interactive'), python=sys.version.split()[0],
                          numpy=metadata.version('numpy') if args.scan == 'numpy' else None,
                          parameters=args.parameters, compared=result['total']['parameters'], expected=expected,
                          measured=measured, shards=args.shards, sample_per_tensor=cap, complete=cover['complete'],
                          seconds=elapsed, peak_mib=peak)))
    if args.identical:
        for row in [*result['tensors'], result['total']]:
            norm = math.sqrt(sum(x*x for x in left) * (row['parameters'] // 4))
            if (row['norm'] != norm or row['other_norm'] != norm or row['largest_change'] != 0
                    or row['difference_norm'] != 0 or row['cosine'] != 1):
                sys.exit('Identical model scan missed an analytical norm or change.')
    if (cover['complete'] != (compared == args.parameters) or len(result['tensors']) != len(sizes)
            or result['unread'] or result['total']['nonfinite'] or cover['compared_parameters'] != compared
            or cover['here_parameters'] != args.parameters or cover['other_parameters'] != args.parameters
            or result['total']['parameters'] != compared or measured is None
            or not math.isclose(measured, expected, rel_tol=1e-12) or peak >= 128):
        sys.exit('Comparison missed its coverage, accuracy or memory target.')


if __name__ == '__main__':
    main()
