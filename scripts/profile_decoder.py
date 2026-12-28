"""Run only inside a generated B3 CPU benchmark. Keep train.py and its compatibility key intact."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch


def pressure():
    result = {}
    for key in ('cpu', 'io'):
        line = Path('/proc/pressure', key).read_text().splitlines()[0]
        if not line.startswith('some '):
            raise ValueError('Need Linux pressure stall information.')
        fields = dict(token.split('=') for token in line.split()[1:])
        result[key] = dict(avg10=float(fields['avg10']), total=int(fields['total']))
    return result


def sample():
    result = {key: row['total'] for key, row in pressure().items()}
    try:
        runtime, waiting, _ = map(int, Path('/proc/thread-self/schedstat').read_text().split())
    except (OSError, ValueError):
        runtime = waiting = None
    return dict(wall=time.perf_counter_ns(), process=time.process_time_ns(), runtime=runtime, waiting=waiting, **result)


def difference(start, end):
    spans = {}
    for key, divisor in [('wall', 1e9), ('process', 1e9), ('runtime', 1e9), ('waiting', 1e9), ('cpu', 1e6), ('io', 1e6)]:
        a, b = start[key], end[key]
        if a is None or b is None:
            spans[key] = None
        elif b < a:
            raise ValueError('Host counters moved backwards.')
        else:
            spans[key] = (b - a) / divisor
    if not spans['runtime']:
        spans['runtime'] = spans['waiting'] = None
    return spans


def profile(train):
    phases = {key: dict(count=0, seconds=0.0, cpu=0.0) for key in ('update', 'serialize', 'sync', 'hash')}
    boundaries = []

    def timed(key, fn):
        def record(*args, **kwargs):
            if len(boundaries) != 1:
                return fn(*args, **kwargs)
            row = phases[key]
            start, cpu = time.perf_counter_ns(), time.process_time_ns()
            result = fn(*args, **kwargs)
            row['seconds'] += (time.perf_counter_ns() - start) / 1e9
            row['cpu'] += (time.process_time_ns() - cpu) / 1e9
            row['count'] += 1
            return result
        return record

    measured = timed('update', train.Fit.update)

    def update(fit, measurement):
        if fit.step == train.WARMUP:
            boundaries.append(sample())
        result = measured(fit, measurement)
        if fit.step == fit.total:
            boundaries.append(sample())
        return result

    with patch.object(train.Fit, 'update', update), patch.object(train.Fit, 'write', timed('serialize', train.Fit.write)), \
            patch.object(os, 'fsync', timed('sync', os.fsync)), \
            patch.object(hashlib, 'file_digest', timed('hash', hashlib.file_digest)):
        train.main()
    start, end = boundaries
    return dict(phases=phases, window=difference(start, end), affinity=sorted(os.sched_getaffinity(0)))


if __name__ == '__main__':
    core = int(sys.argv.pop(1))
    if core not in os.sched_getaffinity(0) or os.environ.get('CUDA_VISIBLE_DEVICES') != '':
        raise ValueError('Expected a permitted core and a CPU-only launch.')
    os.sched_setaffinity(0, {core})
    import train

    output = Path(sys.argv[3])
    print('BENCH_STAGE_STARTED fit', flush=True)
    result = profile(train)
    with (output / 'host.json').open('x') as stream:
        json.dump(result, stream, allow_nan=False, indent=2)
