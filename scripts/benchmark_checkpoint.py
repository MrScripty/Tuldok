"""B1b. Replay a completed CPU benchmark's decoder checkpoint without loading any model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
from statistics import median
import sys
import tempfile
from time import perf_counter, process_time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tuldok_log import checkpoints  # noqa: E402


def stalls():
    """System-wide time in microseconds when at least one task was stalled."""
    result = {}
    for resource in ('cpu', 'io'):
        try:
            line = Path('/proc/pressure', resource).read_text().splitlines()[0]
        except OSError:
            continue
        result[resource] = int(line.split('total=')[1])
    return result


def measure(directory, data, expected, engine):
    timings = dict(write=0.0, sync=0.0, digest=0.0)

    def timed(key, operation):
        def run(*args, **kwargs):
            start = perf_counter()
            result = operation(*args, **kwargs)
            timings[key] += perf_counter() - start
            return result
        return run

    def copy(stream):
        for start in range(0, len(data), 1 << 20):
            block = data[start:start + (1 << 20)]
            if stream.write(block) != len(block):
                raise OSError('Incomplete write.')
        stream.flush()

    write = timed('write', copy)
    path = directory / 'state.pt'
    writer = checkpoints.CheckpointWriter(directory, compatibility=expected, keep_last=1)
    # Single-threaded diagnostic process. All sync and digest calls still execute.
    with patch.object(os, 'fsync', timed('sync', os.fsync)), \
            patch.object(hashlib, 'file_digest', timed('digest', hashlib.file_digest)):
        before = stalls()
        cpu = process_time()
        start = perf_counter()
        if engine == 'direct':
            with path.open('xb') as stream:
                write(stream)
                os.fsync(stream.fileno())
        elif engine == 'tuldok':
            saved = writer.save(24, write)
        else:
            raise ValueError('Unknown writer.')
        seconds = perf_counter() - start
        consumed = process_time() - cpu
        pressure = {k: v - before[k] for k, v in stalls().items() if k in before}
    if engine == 'direct':
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    else:
        with checkpoints.open_checkpoint(directory, 24, identity=saved.identity, compatibility=expected):
            digest = saved.sha256
    if digest != expected:
        raise ValueError('Saved checkpoint differs from the source.')
    return dict(engine=engine, seconds=seconds, cpu_seconds=consumed, phases=timings, stall_us=pressure, sha256=digest)


def compare(root, data, expected):
    if not data or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Use the checkpoint matching the B1 report.')
    pairs = []
    order = ['direct', 'tuldok']
    for _ in range(4):
        pair = {}
        for engine in order:
            if shutil.disk_usage(root).free < 3 << 30:
                raise RuntimeError('Need at least 3 GiB free.')
            with tempfile.TemporaryDirectory(dir=root) as work:
                pair[engine] = measure(Path(work), memoryview(data), expected, engine)
        pairs.append(pair)
        order.reverse()
    extra = median(p['tuldok']['seconds'] - p['direct']['seconds'] for p in pairs)
    return dict(protocol='B1b', size=len(data), pairs=pairs, median_extra_seconds=extra)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('benchmark', type=Path, help='directory containing report.json from a full B1 run')
    root = parser.parse_args().benchmark
    report = json.loads((root / 'report.json').read_bytes())
    if report['quick'] or report['protocol'] != 'B1':
        raise ValueError('Use a complete B1 study.')
    expected = report['studies']['byte-decoder']['fingerprint']['checkpoint']
    source = root / 'byte-decoder/direct/products/fit/state.pt'
    with source.open('rb') as stream:
        data = stream.read((640 << 20) + 1)
    if len(data) > 640 << 20:
        raise ValueError('Expected a decoder checkpoint up to 640 MiB.')
    print(json.dumps(compare(root, data, expected), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
