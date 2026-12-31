"""Prepare and measure B68 using only locally generated, trusted training artifacts."""
from importlib.metadata import version
from itertools import permutations
import json
from pathlib import Path
import shutil
import sys
import tempfile
from time import perf_counter

from b68_worker import RUN, approve
from scripts.benchmark_restarts import ENGINES, base

WORKER = Path(__file__).with_name('b68_worker.py')


def check(root):
    expected = base.read(WORKER.with_name('b33-restarts.json'))['plume-world']
    code = root / 'template/code'
    base.require(base.read(root / 'spec.json') == dict(data='train.npz', settings=expected['settings'])
                 and base.file_digest(code / 'train.py') == expected['trainer']
                 and base.file_digest(code / 'transport.py') ==
                 '5d4e39e54e0393856feec49dd219b668a8c80307933240bb717f289856ff45c2'
                 and base.file_digest(root / 'data/train.npz') == expected['data'], 'Input mismatch.')
    base.require(all(version(k) == v for k, v in expected['versions'].items()), 'Wrong versions.')
    control = base.read(root / 'control.json')
    base.require(base.digest(control['trace']) == expected['trace'] and control['state'] == expected['control'],
                 'Wrong reference.')
    return control


def launch(root, mode, folder, engine, *args):
    return base.invoke(root, sys.executable, WORKER, mode, folder, engine, *args, app=True,
                       variables={'TULDOK_RUN_ID': RUN, 'HF_HUB_OFFLINE': '1', 'PYTHONHASHSEED': '0'})


def prepare(root, dest):
    control = check(root)
    dest.mkdir()
    for engine in ENGINES:
        folder = dest / engine
        folder.mkdir()
        launch(root, 'save', folder, engine)
        base.require(base.read(folder / 'trace.json') == control['trace'][:602], 'Interrupted trace mismatch.')
        expected = base.read(folder / 'published.json')['receipts']
        base.require(json.loads(launch(root, 'review', folder, engine)) ==
                     [[step, 'verified', expected[str(step)]] for step in (602, 600)], 'Failed pristine checks.')
        print(engine, 'two verified saves', flush=True)


def damage(folder, engine, step):
    if engine == 'tuldok':
        path = folder / f'checkpoints-v1/step-{step}/state'
    else:
        path = max((folder / f'step-{step}/saved').iterdir(), key=lambda p: p.stat().st_size)
    with path.open('r+b') as stream:
        byte = stream.read(1)[0]
        stream.seek(0)
        stream.write(bytes([byte ^ 1]))
    return path.name


def refusals(root, source):
    for engine in ENGINES:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / engine
            shutil.copytree(source / engine, folder)
            published = base.read(folder / 'published.json')
            damage(folder, engine, 602)
            rows = json.loads(launch(root, 'review', folder, engine))
            identity = approve(rows, published)
            damage(folder, engine, 600)
            damaged = json.loads(launch(root, 'review', folder, engine))
            base.require(damaged == [[602, 'invalid', None], [600, 'invalid', None]], 'Damage not detected.')
            for invalid in (rows[1:], rows + rows, damaged, [rows[0], [600, 'verified', '0' * 64]]):
                try:
                    approve(invalid, published)
                except ValueError:
                    continue
                raise ValueError('Approved an unexpected decision.')
            try:
                launch(root, 'resume', folder, engine, identity, str(perf_counter()))
            except RuntimeError as error:
                reason = 'digest mismatch' if engine == 'tuldok' else 'Checkpoint identity mismatch'
                if reason not in str(error):
                    raise
            else:
                raise ValueError('Restored a changed save.')
            print(engine, 'refusals passed', flush=True)


def trial(root, source, dest, control, engine, number):
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        folder = Path(tmp) / engine
        shutil.copytree(source / engine, folder)
        name = damage(folder, engine, 602)
        start = perf_counter()
        rows = json.loads(launch(root, 'review', folder, engine))
        identity = approve(rows, base.read(folder / 'published.json'))
        approved = perf_counter() - start
        launch(root, 'resume', folder, engine, identity, str(start))
        result = base.read(folder / 'result.json')
        base.require(result['trace'] == control['trace'][600:] and result['state'] == control['state'],
                     'Recovery diverged.')
        (folder / 'result.json').rename(dest / f'{number}-{engine}.json')
        return dict(round=number, engine=engine, damaged=name, review=rows, approved=approved,
                    ready=result['ready'], restored=result['restored'], times=result['times'],
                    resumed=base.digest(result['trace']), final=base.digest(result['state']))


def measure(root, source, dest):
    control = check(root)
    dest.mkdir()
    for number, order in enumerate([ENGINES, *permutations(ENGINES)]):
        for engine in order:
            row = trial(root, source, dest, control, engine, number)
            with (dest / 'times.jsonl').open('a') as stream:
                print(json.dumps(row, allow_nan=False, separators=(',', ':')), file=stream)
            print(number, engine, round(row['approved'], 4), round(row['times'][-1], 4), flush=True)


if __name__ == '__main__':
    mode, *args = sys.argv[1:]
    {'prepare': prepare, 'refusals': refusals, 'measure': measure}[mode](*(Path(p).resolve() for p in args))
