"""Time fresh decoder launches from a trusted local reference fit, with identical state bytes."""
import argparse
from itertools import permutations
import json
import os
from pathlib import Path
import resource
import shutil
from statistics import median
import sys
from time import perf_counter

from scripts import benchmark_checkpoint_budget as budget, benchmark_decoder as decoder
from scripts import benchmark_research as base, benchmark_restarts as restarts
from scripts.profile_decoder import pressure
from tuldok_log import checkpoints

MODES = ('sequential', 'overlap', 'direct')
ORDERS = (MODES, *permutations(MODES))
CLOCKS = ('restored', 'first', 'past')


def prepare(root, products):
    template, jobs, _, _ = base.prepare(root, 'byte-decoder', 'reference', None)
    settings = jobs['fit']['settings']
    original = base.read(decoder.REFERENCE)['studies']['byte-decoder']
    observed, _ = base.verify_fit(dict(data=products/'data', fit=products/'fit'), jobs, 'tokens')
    base.require(settings == original['settings'] and observed['checkpoint'] and
                 all(original['fingerprint'][k] == v for k, v in observed.items() if k != 'checkpoint'),
                 'Expected an uninterrupted reference fit.')
    data = root/'train.bin'
    shutil.copyfile(products/'data/train.bin', data)
    sys.path.insert(0, str(template/'code'))
    import train

    key = train.compatibility(settings, data)
    state = products/'fit/state.pt'
    step = settings['save_every']

    def copy(stream):
        with state.open('rb') as source:
            shutil.copyfileobj(source, stream)

    item = checkpoints.publish(root, step, copy, compatibility=key)
    receipt = restarts.publish(root, step, key, lambda path: shutil.copyfile(state, path/'state.pt'))
    base.require(item.sha256 == observed['checkpoint'] == base.file_digest(root/'saved/state.pt'),
                 'The two readers need the same verified checkpoint.')
    base.write(root/'restore.json', dict(settings=settings, identity=item.identity, receipt=receipt))
    rows = [json.loads(line) for line in (products/'fit/trace.jsonl').read_text().splitlines()]
    return budget.sources(template), observed, rows[step:step+3]


def worker(mode, started):
    root = Path.cwd()
    sys.path.insert(0, str(root/'template/code'))
    import train

    spec = base.read(root/'restore.json')
    settings = spec['settings']
    data = root/'train.bin'
    selection = root, settings['save_every'], spec['identity']
    imported = perf_counter()
    if mode == 'overlap':
        fit = train.Fit(settings, data, resume=selection, output=root)
    else:
        fit = train.Fit(settings, data)
        if mode == 'direct':
            restarts.Trainer(fit, 'pytorch', root).restore(spec['receipt'])
        else:
            fit.restore(*selection, root)
    restored = perf_counter()
    trace = [fit.update(None)]
    first = perf_counter()
    trace.extend(fit.update(None) for _ in range(2))
    past = perf_counter()
    print(json.dumps(dict(mode=mode, startup=imported-started, restored=restored-started,
                          first=first-started, past=past-started, trace=trace,
                          peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


def summarize(trials):
    expected = [(block, mode) for block, order in enumerate(ORDERS) for mode in order]
    base.require([(r['block'], r['mode']) for r in trials] == expected, 'Missing or reordered launches.')
    medians = {mode: {k: median(r[k] for r in trials if r['block'] and r['mode'] == mode)
                      for k in CLOCKS} for mode in MODES}
    return dict(seconds=medians,
                restore_ratio=medians['overlap']['restored']/medians['sequential']['restored'],
                progress_ratio=medians['overlap']['past']/medians['direct']['past'])


def measure(root, products):
    base.require(not root.is_relative_to(base.ROOT) and not root.is_relative_to(products),
                 'Choose a new private directory outside the checkout and fit.')
    cores = sorted(os.sched_getaffinity(0))
    base.require(len(cores) == 2, 'Choose two CPUs with taskset.')
    root.mkdir(mode=0o700)
    sources, control, trace = prepare(root, products)
    report = dict(sources=sources, control=control, trace=trace, cores=cores, trials=[],
                  python=sys.version.split()[0], harness=base.file_digest(Path(__file__)))
    script = ('import sys;sys.path.insert(0,sys.argv[1]);from scripts.benchmark_decoder_restore import worker;'
              'worker(sys.argv[2],float(sys.argv[3]))')
    for block, order in enumerate(ORDERS):
        for mode in order:
            initial = pressure()
            # Only warmups write bytecode, always outside study and interpreter directories.
            flags = ['-I', '-X', 'pycache_prefix='+str(root/'cache')]
            if block:
                flags.append('-B')
            row = json.loads(base.invoke(root, sys.executable, *flags, '-c', script, base.ROOT, mode,
                                         str(perf_counter())))
            base.require(row['mode'] == mode and row.pop('trace') == trace, 'Resumed updates diverged.')
            base.require(0 < row['peak_kib'] <= 3*1024**2, 'Trainer RSS exceeded the comparison limit.')
            report['trials'].append(dict(row, block=block, pressure=initial))
            base.write(root/'progress.json', report)
            print(block, mode, row['restored'], row['past'], flush=True)
    report['summary'] = summarize(report['trials'])
    base.write(root/'report.json', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('products', type=Path, help='Direct products directory containing data and fit.')
    args = parser.parse_args()
    measure(args.destination.resolve(), args.products.resolve())
