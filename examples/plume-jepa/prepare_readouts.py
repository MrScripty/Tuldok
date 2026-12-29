"""Create a local Tuldok project for the independent plume readout replication."""
import argparse
from itertools import product
import json
from pathlib import Path
import shutil
import sys

from tuldok_project import v1

HERE = Path(__file__).resolve().parent
SIMULATOR = HERE.parent / 'plume-world' / 'code'
sys.path[:0] = [str(HERE.parent), str(SIMULATOR)]
from study_runtime import training_packages  # noqa: E402
from jepa import WARMUP  # noqa: E402
from prepare import write  # noqa: E402
from readout_data import COUNTS, QUICK  # noqa: E402

SEEDS = (203, 211, 223, 227, 233, 239, 251, 263, 269, 277, 281, 293)


def crossings(quick):
    seeds = (307, 311) if quick else (227, 233)
    return product(seeds, seeds, ('original', 'reverse'))


def record_design(project, controls, short):
    """Declare one design path through each seed's grid and keep all its one-factor controls."""
    cells = {}
    for path in sorted((project/'recipes').glob('*.json')):
        doc = json.loads(path.read_bytes())
        cfg = doc['run']['settings']
        seed = cfg['seed']
        levels = tuple(cfg[key] for key in controls(seed))
        if (seed, levels) in cells:
            raise ValueError(f'A design factor is missing for {path.stem}')
        cells[seed, levels] = path, doc

    for (seed, levels), (path, doc) in cells.items():
        cfg = doc['run']['settings']
        doc.update(group=f'seed-{seed}', labels=dict(short=short.format(**cfg)))
        comparisons = []
        for i, (key, base) in enumerate(controls(seed).items()):
            if levels[i] == base:
                continue
            other = levels[:i] + (base,) + levels[i+1:]
            if (seed, other) not in cells:
                raise ValueError(f'Missing {key} control for {path.stem}')
            control = cells[seed, other][0]
            comparisons.append(dict(recipe='recipes/'+control.stem,
                                    explanation=f'Vary {key} from {base} to {levels[i]} at seed {seed}.'))
        if comparisons:
            # Undo the last changed factor first. Every step removes one difference.
            doc.update(derived_from=comparisons[-1]['recipe'], change='training-policy', compared_with=comparisons)

    manifest = project/'tuldok.json'
    study = json.loads(manifest.read_bytes())
    study['groups'] = [dict(id=f'seed-{seed}', title=f'Seed {seed}') for seed in sorted({s for s, _ in cells})]
    manifest.write_text(json.dumps(study, indent=2)+'\n')
    for path, doc in cells.values():
        path.write_text(json.dumps(doc, indent=2)+'\n')


def prepare(root, quick, training_width=False, crossed_seeds=False):
    templates(root, quick, training_width, crossed_seeds)
    if crossed_seeds:
        record_design(root/'project', lambda seed: dict(stream=seed, order='original', objective='direct'),
                      '{objective:.1} w{stream} {order}')
    elif training_width:
        record_design(root/'project', lambda seed: dict(training_width='ordinary', objective='direct'),
                      '{objective} {training_width}')
    else:
        record_design(root/'project', lambda seed: dict(objective='direct'), '{objective}')


def templates(root, quick, training_width=False, crossed_seeds=False):
    """Generate the shared starting files. Record the design only after final names and controls are known."""
    if training_width and crossed_seeds:
        raise ValueError('Choose one intervention')
    packages = training_packages(False)
    root.mkdir()
    project, code = root/'project', root/'code'
    title = 'Does training width affect the ranking?' if training_width else 'Does the plume readout change the ranking?'
    if crossed_seeds:
        title = 'Does the readout reversal follow initialization, sampled windows or batch order?'
    v1.initialize(project, title, code_root='../code')
    code.mkdir()
    for name in ('readout_data.py', 'jepa.py', 'fit_readouts.py', 'score_readouts.py'):
        shutil.copy2(HERE/name, code)
    shutil.copy2(SIMULATOR/'simulate.py', code)
    shutil.copytree(HERE.parents[1]/'tuldok_log', code/'tuldok_log',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))

    def define(kind, name, **fields):
        write(project/(kind+'s')/(name+'.json'), dict(format='tuldok_definition_v1', kind=kind, **fields))

    def command(script, args, sources, outputs, **fields):
        return dict(command=['python', script, *args, '{output}'], environment='environments/python',
                    sources=[script, 'simulate.py', *sources], outputs=outputs,
                    env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                    resources=dict(cpu_threads=1, wall_hours=0.1666, disk_gb=0.25), **fields)

    def data(split):
        return {'from': 'datasets/plumes', 'output': split}

    define('environment', 'python', title='CPU PyTorch', device='cpu', packages=packages,
           python=f'{sys.version_info.major}.{sys.version_info.minor}')
    counts = QUICK if quick else COUNTS
    files = {split: dict(path=split+'.npz', role='data') for split in counts}
    files['scenes'] = dict(path='scenes.json', role='report')
    dataset = command('readout_data.py', ['quick' if quick else 'full'], [], files)
    if training_width:
        dataset['command'].append('training-width')
    define('dataset', 'plumes', title='Paired plume families', splits=counts,
           run=dataset)
    subjects = []
    widths = ('ordinary', 'narrow') if training_width else ('ordinary',)
    schedule = dict(direct=8, jepa=8) if quick else dict(direct=698, jepa=687)
    seeds = (307, 311) if quick else SEEDS
    cells = crossings(quick) if crossed_seeds else ((seed, None, None) for seed in seeds)
    for seed, stream, order in cells:
        for width, objective in product(widths, schedule):
            name = f'{objective}-s{seed}'
            settings = dict(width=16, batch=8, seed=seed, objective=objective, conditioned=True,
                            paired_steps=schedule['jepa'])
            if training_width:
                name = f'{width}-{name}'
                settings.update(training_width=width, updates=schedule)
            else:
                settings['steps'] = schedule[objective] - WARMUP
            if crossed_seeds:
                name += f'-w{stream}-{order}'
                settings.update(stream=stream, order=order)
            outputs = dict(probe=dict(path='probe.safetensors', role='weights'), report=dict(path='fit.json', role='report'))
            run = command('fit_readouts.py', ['{inputs.data}', '{inputs.calibration}', '{settings}'],
                          ['jepa.py', 'tuldok_log'], outputs, settings=settings,
                          inputs=dict(data=data('train'), calibration=data('validation')))
            define('recipe', name, title=name, run=run)
            subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/probe.safetensors'))
    metrics = []
    for domain in ('ordinary', 'sharp'):
        metrics.append(dict(id=domain, title=domain.title()+' relative error', better='lower'))
        metrics.append(dict(id=domain+'_change', title=domain.title()+' change in error', better='lower'))
    run = command('score_readouts.py', ['{inputs.data}', '{subject}', '{subject.name}', '{benchmark.name}'],
                  ['fit_readouts.py', 'jepa.py'], dict(results=dict(path='results.json', role='results'),
                                                      fields=dict(path='fields.npz', role='report')),
                  inputs=dict(data=data('test')))
    define('benchmark', 'test', title='Plume fronts', subjects=subjects, run=run, metrics=metrics,
           summary=dict(group_by=['method', 'future']), cases=dict(dataset='datasets/plumes', split='test',
                                                                  count=counts['test']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--quick', action='store_true')
    intervention = parser.add_mutually_exclusive_group()
    intervention.add_argument('--crossed-seeds', action='store_true', help='cross initial weights, windows and batch order')
    intervention.add_argument('--training-width', action='store_true', help='cross objective with ordinary and narrow training')
    args = parser.parse_args()
    prepare(args.destination, args.quick, args.training_width, args.crossed_seeds)
