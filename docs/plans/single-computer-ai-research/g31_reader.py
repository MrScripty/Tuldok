"""Run in the prepared CPU directory, with the new package on PYTHONPATH."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from tuldok_log import MemoryMeter

sys.path.append(str(Path.cwd()))
from train import Fit  # noqa: E402


def collect(reader, fit):
    meter = reader(fit.model, fit.optimizer)
    for phase in ('first', 'second', 'third', 'fourth'):
        meter.sample(phase)
    return meter.summary()


def main():
    spec = spec_from_file_location('tuldok_log.previous', sys.argv[1])
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    readers = [previous.MemoryMeter, MemoryMeter]
    cfg = json.loads(Path('decoder.json').read_bytes())['run']['settings']
    if cfg['device'] != 'cpu':
        raise ValueError('Use the CPU rehearsal configuration.')
    fit = Fit(cfg, Path('train.bin'))
    fit.update(None)
    samples = []
    for index in range(110):
        times, reports = [None, None], [None, None]
        for mode in (index % 2, 1 - index % 2):
            start = perf_counter_ns()
            reports[mode] = collect(readers[mode], fit)
            times[mode] = perf_counter_ns() - start
        if reports[0] != reports[1]:
            raise ValueError('Storage reports disagree.')
        if index >= 10:
            samples.append(times)
    print(json.dumps(samples))


if __name__ == '__main__':
    main()
