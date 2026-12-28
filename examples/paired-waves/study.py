"""Prepare or inspect a four-seed learning-rate study with the tiny project's CPU trainer."""
import argparse
from importlib import metadata
import json
from pathlib import Path
import shutil
import sys

from tuldok_project import v1

TEMPLATE = Path(__file__).resolve().parents[1] / 'tiny-project'
SEEDS = (3, 7, 11, 19)
RATES = (0.001, 0.002)
TARGET = 'benchmarks/held-out'


def _load(reference):
    return json.loads((TEMPLATE / 'project' / (reference + '.json')).read_text(encoding='utf-8'))


def _save(folder, reference, document):
    path = folder / (reference + '.json')
    path.parent.mkdir(exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(document, stream, indent=2)
        stream.write('\n')


def _cpu(document):
    block = document['run']
    block['environment'] = 'environments/cpu'
    block['resources'] = dict(cpu_threads=1, wall_hours=0.05)
    block.pop('env', None)
    if document['kind'] != 'dataset':
        block['command'] += ['--device', 'cpu']
    return document


def prepare(directory):
    """Emit ordinary editable definitions. The caller controls Git and execution."""
    packages = {name: metadata.version(name) for name in ('torch', 'numpy')}
    if not packages['torch'].endswith('+cpu'):
        raise SystemExit('Use a CPU-only PyTorch interpreter for this example.')
    directory.mkdir()
    code, project = directory / 'code', directory / 'project'
    code.mkdir()
    for name in ('bench.py', 'make_waves.py', 'train.py', 'net.py'):
        shutil.copyfile(TEMPLATE / 'code' / name, code / name)
    manifest = v1.initialize(project, 'Paired wave fits', code_root='../code')
    environment = _load('environments/cpu')
    environment.update(title='CPU PyTorch', packages=packages, python=f'{sys.version_info.major}.{sys.version_info.minor}')
    _save(project, 'environments/cpu', environment)
    _save(project, 'datasets/waves', _cpu(_load('datasets/waves')))
    _save(project, 'models/small-net', _load('models/small-net'))
    benchmark = _cpu(_load(TARGET))
    benchmark.update(title='Paired CPU fits', subjects=[])
    recipe = _cpu(_load('recipes/small-net-a'))
    del recipe['run']['settings_file']
    del recipe['description']
    for seed in SEEDS:
        for side, rate in enumerate(RATES):
            name = f'wave-{side}-{seed}'
            recipe['title'] = f'Adam at {rate}, seed {seed}'
            recipe['run']['settings'] = dict(seed=seed, learning_rate=rate, updates=200, batch=256)
            _save(project, 'recipes/' + name, recipe)
            benchmark['subjects'].append(dict(name=name, recipe='recipes/' + name, argument='model:{recipe}/model.pt'))
    _save(project, TARGET, benchmark)
    return manifest


def report(directory, *, unit='fit', interval_method='bootstrap'):
    """Find the benchmark products, then pin their exact IDs for the analysis."""
    project = directory / 'project'
    with v1.Project(project) as client:
        plan = client.plan(TARGET)
        if any(item['kind'] != 'environment' and item['action'] != 'built' for item in plan['steps']):
            raise SystemExit('Review the benchmark plan and build the outstanding work first.')
        rows = client.call('products', reference=TARGET)['products']
    runs = {row['subject']: row['run_id'] for row in rows}
    if runs.keys() != {f'wave-{side}-{seed}' for seed in SEEDS for side in (0, 1)}:
        raise SystemExit('Expected both wave subjects for each planned seed. Check the project and build.')
    pairs = [[runs[f'wave-{side}-{seed}'] for side in (0, 1)] for seed in SEEDS]
    result = v1.uncertainty(project, 'error', pairs, unit=unit, interval_method=interval_method)
    for seed, pair in zip(SEEDS, result['pairs'], strict=True):
        for side in ('baseline', 'candidate'):
            if not pair[side]['fit'] or pair[side]['fit']['seed'] != seed:
                raise SystemExit('Recorded seeds differ from the study. Review the recipe settings.')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'report'])
    parser.add_argument('directory', type=Path)
    parser.add_argument('--unit', choices=['fit', 'fit-case'], help='report across seeds or across seeds and waves')
    parser.add_argument('--interval-method', choices=['bootstrap', 'paired-t'],
                        help='paired-t assumes independent normal differences across seeds on fixed waves')
    args = parser.parse_args()
    try:
        if args.action == 'prepare':
            if args.unit or args.interval_method:
                parser.error('Use --unit and --interval-method with report.')
            prepare(args.directory)
            print('Prepared', args.directory / 'project')
            return 0
        result = report(args.directory, unit=args.unit or 'fit', interval_method=args.interval_method or 'bootstrap')
    except (OSError, metadata.PackageNotFoundError, v1.Error) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['interval'] else 3


if __name__ == '__main__':
    raise SystemExit(main())
