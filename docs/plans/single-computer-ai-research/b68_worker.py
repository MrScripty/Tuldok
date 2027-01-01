"""B68 workers for trusted, disposable B33 plume copies only."""
import json
from pathlib import Path
import sys
from time import perf_counter

from scripts.benchmark_restarts import Trainer, base, validate

RUN = 'plume-b68'
STEPS = (600, 602)


def trainer(root, folder, engine):
    # Keep this checkout's checkpoint library ahead of the old bundled copy.
    sys.path.append(str(root / 'template/code'))
    import train

    fit = train.Fit(root / 'data/train.npz', base.read(root / 'spec.json')['settings'])
    return Trainer(fit, engine, folder)


def slot(folder, engine, step):
    return folder if engine == 'tuldok' else folder / f'step-{step}'


def save(root, folder, engine):
    run = trainer(root, folder, engine)
    receipts, trace = {}, []
    for step in STEPS:
        while run.fit.step < step:
            trace.append(run.fit.update(None))
        run.step = step
        run.folder = slot(folder, engine, step)
        if engine != 'tuldok':
            run.folder.mkdir()
        receipt = run.save()
        receipts[str(step)] = receipt['identity'] if engine == 'tuldok' else receipt
    base.write(folder / 'published.json', dict(run=RUN, key=run.fit.key, receipts=receipts))
    base.write(folder / 'trace.json', trace)


def review(folder, engine):
    record = base.read(folder / 'published.json')
    receipts = record['receipts']
    base.require(record['run'] == RUN and set(receipts) == {'600', '602'}, 'Unexpected publications.')
    if engine == 'tuldok':
        from tuldok_log import checkpoints

        report = checkpoints.verify_recent(folder, RUN)
        base.require(report['count'] == 2 and not report['unpublished_writes'], 'Unexpected inventory.')
        rows = []
        for entry in report['checkpoints']:
            if entry['status'] == 'verified':
                item = checkpoints.inspect_checkpoint(folder, entry['step'])
                base.require(item.compatibility == record['key'] and item.identity == entry['identity'],
                             'Wrong trainer or changed identity.')
            rows.append([entry['step'], entry['status'], entry.get('identity')])
        return rows

    rows = []
    for path in sorted(folder.glob('step-*'), key=lambda path: int(path.name[5:]), reverse=True):
        step = int(path.name[5:])
        identity = receipts[str(step)]
        try:
            validate(path / 'saved', step, record['key'], identity)
        except ValueError:
            rows.append([step, 'invalid', None])
        else:
            rows.append([step, 'verified', identity])
    return rows


def approve(rows, publications):
    # Test oracle only. Never let this benchmark pick an alternative silently.
    identity = publications['receipts']['600']
    base.require(rows == [[602, 'invalid', None], [600, 'verified', identity]], 'Unexpected review.')
    return identity


def resume(root, folder, engine, identity, started):
    run = trainer(root, slot(folder, engine, 600), engine)
    import torch

    torch.manual_seed(987654)
    run.fit.rng.manual_seed(654321)
    ready = perf_counter() - started
    run.restore({'identity': identity} if engine == 'tuldok' else identity)
    restored = perf_counter() - started
    trace, times = [], []
    while run.fit.step < run.fit.total:
        trace.append(run.fit.update(None))
        if run.fit.step <= 603:
            times.append(perf_counter() - started)
    base.write(folder / 'result.json', dict(ready=ready, restored=restored, times=times,
                                            trace=trace, state=run.state()))


if __name__ == '__main__':
    mode, path, name, *args = sys.argv[1:]
    if mode == 'save':
        save(Path.cwd(), Path(path), name)
    elif mode == 'review':
        print(json.dumps(review(Path(path), name)))
    elif mode == 'resume':
        resume(Path.cwd(), Path(path), name, args[0], float(args[1]))
    else:
        raise ValueError('Unknown worker mode.')
