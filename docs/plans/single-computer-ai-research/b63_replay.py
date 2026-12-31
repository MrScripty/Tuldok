"""Compare allocation strategies using a private copy of B48's trusted starts directory."""
import json
import os
from pathlib import Path
import resource
from statistics import median
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts import benchmark_checkpoint_budget as budget, benchmark_research as base
from scripts.benchmark_restarts import Trainer
from scripts.profile_decoder import pressure

MODES = ('managed', 'managed_empty', 'direct', 'direct_empty')
ORDERS = ('ABCD', 'ABDC', 'BCAD', 'CDBA', 'DACB')
CLOCKS = ('restored', 'first', 'past')


def worker(mode, start):
    root = Path.cwd()
    sys.path.insert(0, str(root/'template/code'))
    import train
    import torch

    class EmptyFit(train.Fit):
        def _construct(self):
            cfg = self.cfg
            with torch.device('meta'):
                model = train.Decoder(cfg)
            self.model = model.to_empty(device='cpu')
            self.optimizer = torch.optim.AdamW(self.model.parameters(), lr=cfg['lr'], betas=(0.9, 0.95),
                                               weight_decay=0.1, foreach=False, fused=False)
            self.schedule = torch.optim.lr_scheduler.CosineAnnealingLR(
                self.optimizer, self.total, eta_min=cfg['lr'] / 10)
            self.step = 0

    spec = base.read(root/'restore.json')
    cfg = spec['settings']
    base.require(cfg['device'] == 'cpu' and cfg['save_every'] == 24, 'Expected the B48 CPU fit.')
    factory = EmptyFit if mode.endswith('_empty') else train.Fit
    if mode.startswith('direct'):
        fit = factory(cfg, root/'train.bin')
        Trainer(fit, 'pytorch', root).restore(spec['receipt'])
    else:
        fit = factory(cfg, root/'train.bin', resume=(root, 24, spec['identity']), output=root)
    restored = perf_counter() - start
    trace = [fit.update(None)]
    first = perf_counter() - start
    trace.extend(fit.update(None) for _ in range(2))
    past = perf_counter() - start
    state = Trainer(fit, 'pytorch', root).state()
    print(json.dumps(dict(mode=mode, restored=restored, first=first, past=past, trace=trace,
                          state=state, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


def launches():
    for block, order in enumerate(ORDERS):
        for letter in order:
            yield block, MODES[ord(letter) - ord('A')]


def summarize(rows):
    base.require([(r['block'], r['mode']) for r in rows] == list(launches()), 'Incomplete launch sequence.')
    times = {}
    for mode in MODES:
        group = [r for r in rows if r['block'] and r['mode'] == mode]
        times[mode] = {k: median(r[k] for r in group) for k in CLOCKS}
    empty = times['managed_empty']
    return dict(seconds=times, restore_ratio=empty['restored']/times['managed']['restored'],
                progress_ratio=empty['past']/min(times[m]['past'] for m in ('direct', 'direct_empty')))


def measure(root):
    cores = sorted(os.sched_getaffinity(0))
    base.require(len(cores) == 2, 'Choose two CPUs.')
    old = base.read(root/'report.json')
    base.require(old['sources'] == budget.sources(root/'template'), 'Changed trainer sources.')
    base.require([r['step'] for r in old['trace']] == [25, 26, 27], 'Missing reference updates.')
    out = root/'allocation'
    out.mkdir(mode=0o700)
    script = Path(__file__).resolve()
    report = dict(cores=cores, python=sys.version.split()[0], harness=base.file_digest(script),
                  sources=old['sources'], control=old['control'], trace=old['trace'], trials=[])
    for block, mode in launches():
        flags = ['-I', '-X', 'pycache_prefix='+str(out/'cache')]
        if block:
            flags.append('-B')
        initial = pressure()
        row = json.loads(base.invoke(root, sys.executable, *flags, script, mode, str(perf_counter())))
        base.require(row['mode'] == mode and row.pop('trace') == old['trace'], 'Training diverged.')
        state = row.pop('state')
        base.require(state == report.setdefault('state', state), 'State mismatch after step 27.')
        base.require(0 < row['peak_kib'] <= 3*1024**2, 'Trainer RSS exceeded limit.')
        report['trials'].append(dict(row, block=block, pressure=initial))
        base.write(out/'progress.json', report)
        print(block, mode, row['restored'], row['past'], flush=True)
    report['summary'] = summarize(report['trials'])
    base.write(out/'results.json', report)


if __name__ == '__main__':
    if len(sys.argv) == 2:
        measure(Path(sys.argv[1]).resolve(strict=True))
    else:
        worker(sys.argv[1], float(sys.argv[2]))
