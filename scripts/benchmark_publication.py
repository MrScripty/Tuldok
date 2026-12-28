"""Compare two trusted local writers on trusted CPU training states. See B19 for the protocol."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
from statistics import median
import subprocess
import sys
import tempfile
import time


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def measure(checkout, source, step, destination):
    sys.path.insert(0, str(checkout))
    import torch
    from tuldok_log import checkpoints

    if torch.get_num_threads() != 1 or os.environ.get('CUDA_VISIBLE_DEVICES') != '':
        raise RuntimeError('Use one CPU math thread with CUDA hidden.')
    original = checkpoints.inspect_checkpoint(source, step)
    with checkpoints.open_checkpoint(source, step, identity=original.identity,
                                     compatibility=original.compatibility) as stream:
        state = torch.load(stream, map_location='cpu', weights_only=True)
    if state['step'] != step or state['key'] != original.compatibility:
        raise ValueError('Unexpected state or step.')

    writer = checkpoints.CheckpointWriter(destination, compatibility=original.compatibility)
    pressure = Path('/proc/pressure/cpu').read_text().splitlines()[0]
    start_cpu = time.process_time()
    start = time.perf_counter()
    saved = writer.save(step, lambda stream: torch.save(state, stream))
    wall = time.perf_counter() - start
    cpu = time.process_time() - start_cpu
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with checkpoints.open_checkpoint(destination, step, identity=saved.identity,
                                     compatibility=original.compatibility) as stream:
        restored = torch.load(stream, map_location='cpu', weights_only=True)
    compare(state, restored, torch)
    return dict(wall=wall, cpu=cpu, rss_kib=peak, cpu_pressure=pressure, writer=digest(Path(checkpoints.__file__)),
                source=original.sha256, output=saved.sha256, size=saved.size, step=step,
                torch=torch.__version__, affinity=sorted(os.sched_getaffinity(0)))


def compare(left, right, torch):
    if type(left) is not type(right):
        raise ValueError('Different types after loading.')
    if isinstance(left, dict):
        if left.keys() != right.keys():
            raise ValueError('Different state fields.')
        for key in left:
            compare(left[key], right[key], torch)
    elif isinstance(left, (list, tuple)):
        for a, b in zip(left, right, strict=True):
            compare(a, b, torch)
    elif torch.is_tensor(left):
        torch.testing.assert_close(left, right, rtol=0, atol=0, check_stride=True)
    elif left != right:
        raise ValueError('Different training state.')


def trials(before, after, source, step, scratch):
    common, writers, rows = {}, {}, []
    engines = [('before', before), ('after', after)]
    env = dict(os.environ, CUDA_VISIBLE_DEVICES='', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
               MKL_NUM_THREADS='1')
    for pair in range(1, 7):
        for engine, checkout in engines:
            if shutil.disk_usage(scratch).free < 3 << 30:
                raise RuntimeError('Need 3 GiB free for a publication trial.')
            with tempfile.TemporaryDirectory(dir=scratch) as destination:
                result = subprocess.run([sys.executable, '-IB', __file__, '--worker', checkout, source,
                                         str(step), destination], check=True, stdout=subprocess.PIPE,
                                        timeout=90, env=env)
            row = json.loads(result.stdout)
            if writers.setdefault(engine, row['writer']) != row.pop('writer'):
                raise ValueError('Writer changed during trials.')
            for key in ('source', 'output', 'size', 'step', 'torch', 'affinity'):
                if common.setdefault(key, row[key]) != row.pop(key):
                    raise ValueError(f'Different {key} between trials.')
            rows.append(dict(pair=pair, engine=engine, **row))
            print(step, pair, engine, round(row['wall'], 4), file=sys.stderr, flush=True)
        engines.reverse()
    summary = {}
    for field in ('wall', 'cpu', 'rss_kib'):
        values = {k: median(r[field] for r in rows if r['engine'] == k) for k in writers}
        summary[field] = dict(values, ratio=values['after'] / values['before'])
    return dict(**common, writers=writers, trials=rows, medians=summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('before', 'decoder', 'image', 'scratch'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    report = dict(protocol='B19', python=sys.version.split()[0], script=digest(Path(__file__)))
    for name, step in [('decoder', 24), ('image', 800)]:
        report[name] = trials(args.before.resolve(), root, getattr(args, name).resolve(), step, args.scratch)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--worker']:
        print(json.dumps(measure(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]))))
    else:
        main()
