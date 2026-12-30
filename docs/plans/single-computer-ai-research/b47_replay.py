"""Exercise CPU evaluation failures in new local repositories. Run with PYTHONPATH=."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
from time import perf_counter

from scripts import benchmark_research as base
from scripts.benchmark_research import require

ENGINES = ('metaflow', 'direct', 'tuldok')
FAULT = 'B47 deliberate evaluator failure'
INJECT = f"\n    raise SystemExit('{FAULT}')\n"


def run_flow(flow, mf, retry):
    if flow.engine != 'metaflow':
        return flow.execute(['evaluate'] if retry else base.STAGES)
    command = ['run', '--run-id-file', 'failed.id']
    if retry:
        parent = (flow.root / 'failed.id').read_text().strip()
        command = ['resume', '--origin-run-id', parent, '--run-id-file', 'recovered.id']
    return base.invoke(flow.root, mf, 'flow.py', *command,
                       variables=dict(USER='local', METAFLOW_DEFAULT_DATASTORE='local',
                                      METAFLOW_DEFAULT_METADATA='local'))


def inspect(flow, retry):
    root = flow.root / 'products'
    dirs = {name: root / name for name in base.STAGES}
    expected = list(base.STAGES) + (['evaluate'] if retry else [])
    if flow.engine == 'metaflow':
        require((flow.root / 'launches.log').read_text().splitlines() == expected, 'Wrong Metaflow stages.')
    if flow.engine == 'tuldok':
        rows = json.loads(flow.tu('runs', '--json'))
        products = json.loads(flow.tu('products', '--json'))
        failed, = [r for r in rows if r['state'] == 'failed']
        require(failed['reference'] == base.TARGET and sorted(r['reference'] for r in rows)
                == sorted(flow.refs + ([base.TARGET] if retry else [])), 'Wrong managed stages.')
        require(len(products) == (3 if retry else 2)
                and {p['run_id'] for p in products} == {r['id'] for r in rows if r['state'] == 'succeeded'},
                'Unexpected published product.')
        for p in products:
            dirs[base.STAGES[flow.refs.index(p['reference'])]] = Path(p['directory'])
        if not retry:
            run = json.loads(flow.tu('run', failed['id'], '--json'))
            path = Path(run['directory'])
            require(FAULT in (path / 'stderr.log').read_text() and run['product'] is None,
                    'Missing failure or published bad result.')
            dirs['evaluate'] = path / 'output'
    return dirs


def inventory(dirs):
    return {(name, p.relative_to(dirs[name])): (p.stat().st_ino, p.stat().st_mtime_ns, base.file_digest(p))
            for name in ('data', 'fit') for p in dirs[name].rglob('*') if p.is_file()}


def trial(template, jobs, design, bench, unit, engine, mf):
    start = perf_counter()
    flow = base.Workflow(template, engine, jobs, design, None)
    if engine == 'metaflow':
        shutil.copyfile(Path(__file__).with_name('b47_flow.py'), flow.root / 'flow.py')
        base.write(flow.root / 'commands.json', flow.direct)
        with (flow.root / '.gitignore').open('a') as stream:
            stream.write('/.metaflow/\n/*.id\n/launches.log\n/failed.stderr\n')
        base.commit(flow.root, 'Add local flow')
    times = dict(setup=perf_counter() - start)
    start = perf_counter()
    try:
        run_flow(flow, mf, False)
    except RuntimeError as err:
        times['failure'] = perf_counter() - start
        (template.parent / (engine + '.failure')).write_text(str(err))
        if engine == 'metaflow':
            require(FAULT in (flow.root / 'failed.stderr').read_text(), 'Wrong failed Metaflow task.')
        if engine == 'direct' and FAULT not in str(err):
            raise
    else:
        raise ValueError('Evaluator failure missed.')
    dirs = inspect(flow, False)
    old = inventory(dirs)
    failed = base.verify_results(dirs['evaluate'], bench, design['metric'], 1)
    start = perf_counter()
    if engine != 'tuldok':
        dirs['evaluate'].rename(template.parent / (engine + '-failed-output'))
    times['quarantine'] = perf_counter() - start
    script = flow.root / 'code/evaluate.py'
    text = script.read_text()
    require(text.endswith(INJECT), 'Expected deliberate fault.')
    script.write_text(text.removesuffix(INJECT))
    base.commit(flow.root, 'Repair evaluator')
    start = perf_counter()
    output = run_flow(flow, mf, True)
    times['retry'] = perf_counter() - start
    (template.parent / (engine + '.retry')).write_text(output)
    dirs = inspect(flow, True)
    require(inventory(dirs) == old, 'Earlier products changed.')
    fit, _ = base.verify_fit(dirs, jobs, unit)
    panel = base.verify_results(dirs['evaluate'], bench, design['metric'], 1)
    require(panel == failed, 'Failed candidate differs from repair.')
    return times, dict(fit=fit, validation=panel)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('mf', type=Path)
    parser.add_argument('kmnist', type=Path)
    parser.add_argument('--rehearse', action='store_true')
    args = parser.parse_args()
    root = args.destination.resolve()
    require(not any((p / '.git').exists() for p in root.parents) and args.mf.is_absolute()
            and metadata.version('torch').endswith('+cpu') and os.environ.get('TULDOK_DATABASE_URL'),
            'Choose a fresh folder outside Git, absolute Metaflow Python, CPU PyTorch and isolated PostgreSQL.')
    root.mkdir(mode=0o700)
    (root / 'home').mkdir()
    os.environ.update(HOME=str(root / 'home'), CUDA_VISIBLE_DEVICES='')
    evidence = {}
    for i in range(1 if args.rehearse else 3):
        for study, (_, unit) in base.STUDIES.items():
            base_dir = root / f'{study}-{i}'
            base_dir.mkdir()
            template, jobs, design, bench = base.prepare(base_dir, study, 'quick', args.kmnist.resolve())
            with (template / 'code/evaluate.py').open('a') as stream:
                stream.write(INJECT)
            for engine in ENGINES[i:] + ENGINES[:i]:
                print(i, study, engine, flush=True)
                times, result = trial(template, jobs, design, bench, unit, engine, args.mf)
                require(result == evidence.setdefault(study, result), 'Workflow evidence differs.')
                base.write(base_dir / (engine + '.json'), dict(seconds=times, result=result))


if __name__ == '__main__':
    main()
