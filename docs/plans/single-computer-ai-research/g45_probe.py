"""Compare the G44 CPU walk with the G45 grouped reader in a disposable interpreter."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from time import perf_counter_ns, thread_time_ns

import g45_build
from tuldok_log import memory


def grouped(read):
    class Batched(memory._Census):
        def __init__(self, torch):
            super().__init__(torch)
            self.groups = tuple([] for _ in memory.GROUPS)

        def _tensor(self, group, tensor):
            self.groups[group].append(tensor)

        def finish(self, phase):
            devices = {}
            if any(self.groups):
                counts = read(self.groups)
                stats = {name + '_bytes': value if name in self.present else None
                         for name, value in zip(memory.GROUPS, counts, strict=True)}
                devices['cpu'] = dict(stats, tensor_bytes=sum(counts), allocator=None)
            return dict(phase=phase, skipped_tensors=0, devices=devices)

    return Batched


def fixed(cfg, census):
    from g31_reader import Fit, collect

    spec = spec_from_file_location('tuldok_log.g45', memory.__file__)
    clone = module_from_spec(spec)
    spec.loader.exec_module(clone)
    clone._Census = census
    readers = memory.MemoryMeter, clone.MemoryMeter
    fit = Fit(cfg, Path('train.bin'))
    fit.update(None)
    rows = []
    for i in range(110):
        times, reports = [None, None], [None, None]
        for j in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            cpu = thread_time_ns()
            reports[j] = collect(readers[j], fit)
            times[j] = (perf_counter_ns() - start, thread_time_ns() - cpu)
        if reports[0] != reports[1]:
            raise ValueError('Phase reports differ.')
        if i >= 10:
            rows.append(times)
    return rows


def main(mode, build, digest):
    sys.path.append(str(Path.cwd()))
    if mode != 'original':
        read = g45_build.load(Path(build), digest)
        census = grouped(read)
        if mode == 'verify':
            from g45_verify import verify
            verify(read, census, Path(build))
            return
    cfg = json.loads(Path('decoder.json').read_bytes())['run']['settings']
    if cfg['device'] != 'cpu' or cfg['threads'] != 1:
        raise ValueError('Use the single-thread CPU rehearsal.')
    if mode == 'fixed':
        result = fixed(cfg, census)
    elif mode in ('original', 'batch') and sys.argv[4] in ('1', '5'):
        from probe_cost import measure
        if mode == 'batch':
            memory._Census = census
        result = measure(cfg, int(sys.argv[4]))
    else:
        raise ValueError('Choose verify, fixed, original or batch and a training cadence of 1 or 5.')
    print(json.dumps(result, allow_nan=False))


if __name__ == '__main__':
    main(*sys.argv[1:4])
