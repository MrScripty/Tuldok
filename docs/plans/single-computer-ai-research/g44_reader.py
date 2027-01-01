"""Run from the prepared G40 CPU decoder directory. Supply the previous memory.py."""
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations
import json
from pathlib import Path
import sys
from time import perf_counter_ns, thread_time_ns
import tracemalloc

from g31_reader import Fit, MemoryMeter, collect


def original(name, path):
    spec = spec_from_file_location('tuldok_log.' + name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.MemoryMeter


def compare(readers):
    cfg = json.loads(Path('decoder.json').read_bytes())['run']['settings']
    assert cfg['device'] == 'cpu'
    fit = Fit(cfg, Path('train.bin'))
    fit.update(None)
    expected = collect(readers[0], fit)
    pairs = []
    for rotation in range(22):
        for order in permutations(range(3)):
            row = [None] * 3
            for index in order:
                start = perf_counter_ns()
                cpu = thread_time_ns()
                report = collect(readers[index], fit)
                cpu = thread_time_ns() - cpu
                row[index] = [perf_counter_ns() - start, cpu]
                assert report == expected
            if rotation >= 2:
                pairs.append(row)
    return pairs


def storage(readers):
    import torch

    # One list, 99,999 distinct mappings and a scalar value per mapping.
    # Construct inputs and meter before measuring the additional Python allocations.
    inputs = [dict(layer=i) for i in range(99_999)]
    result = []
    for reader in readers:
        meter = reader(torch.nn.Module())
        tracemalloc.start()
        try:
            meter.sample('containers', inputs=inputs)
            result.append(tracemalloc.get_traced_memory())
        finally:
            tracemalloc.stop()
        assert meter.summary()['samples'][0]['devices'] == {}
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions.')
    readers = [original(name, sys.argv[1]) for name in ('first', 'second')] + [MemoryMeter]
    print(json.dumps(dict(paired_ns=compare(readers), live_and_peak_bytes=storage(readers))))
