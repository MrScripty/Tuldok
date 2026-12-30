"""Create a self-contained paired study with only the training split wired to the recipe."""
import argparse
import json
from pathlib import Path
import shutil
import sys

from tuldok_project import v1

HERE = Path(__file__).resolve().parent
SIMULATOR = HERE.parent / 'plume-world' / 'code'
sys.path[:0] = [str(HERE.parent), str(SIMULATOR)]
from study_runtime import training_packages  # noqa: E402
from simulate import COUNTS  # noqa: E402
from jepa import CONVENTION, WARMUP, cost  # noqa: E402


def write(path, doc):
    path.parent.mkdir(exist_ok=True)
    with path.open('x') as stream:
        json.dump(doc, stream, indent=2)
        stream.write('\n')


def prepare(root, quick):
    packages = training_packages(False)
    root.mkdir()
    project, code = root / 'project', root / 'code'
    v1.initialize(project, 'Do commands improve prediction in feature space?', code_root='../code')
    code.mkdir()
    shutil.copy2(HERE / 'jepa.py', code)
    shutil.copy2(HERE / 'evaluate.py', code)
    shutil.copy2(SIMULATOR / 'simulate.py', code)
    shutil.copy2(SIMULATOR / 'forecast_trace.py', code)
    shutil.copytree(HERE.parents[1] / 'tuldok_log', code / 'tuldok_log',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))

    def define(kind, name, title, **fields):
        write(project / (kind + 's') / (name + '.json'),
              dict(format='tuldok_definition_v1', kind=kind, title=title, **fields))

    def command(args, outputs, split=None, settings=None):
        run = dict(command=['python', *args, '{output}'], environment='environments/python', sources=['simulate.py'],
                   env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                   resources=dict(cpu_threads=1, wall_hours=0.1666, disk_gb=0.25),
                   outputs={k: dict(path=p, role=r) for k, (p, r) in outputs.items()})
        if split:
            run['inputs'] = {'data': {'from': 'datasets/plumes', 'output': split}}
            run['sources'].append('jepa.py')
        if split and not settings:
            run['sources'].extend(['evaluate.py', 'forecast_trace.py'])
        if settings:
            run['settings'] = settings
            run['sources'].append('tuldok_log')
        return run

    define('environment', 'python', 'CPU PyTorch', device='cpu', packages=packages,
           python=f'{sys.version_info.major}.{sys.version_info.minor}')
    outputs = {split: (split + '.npz', 'data') for split in COUNTS}
    outputs['scenes'] = ('scenes.json', 'report')
    define('dataset', 'plumes', 'Paired futures', splits=COUNTS, run=command(['simulate.py'], outputs))
    cfg = dict(width=16, steps=(8 if quick else 512) - WARMUP, batch=8, seed=17, conditioned=False)
    weights = dict(model=('model.safetensors', 'weights'), report=('fit.json', 'report'))
    define('recipe', 'jepa', 'Joint embedding predictive architecture',
           run=command(['jepa.py', '{inputs.data}', '{settings}'], weights, 'train', cfg))
    for split in ('validation', 'test'):
        outputs = dict(results=('results.json', 'results'), fields=('fields.npz', 'report'),
                       predictions=('predictions.json', 'report'))
        args = ['evaluate.py', '{inputs.data}', split, '{subject}', '{subject.name}', '{benchmark.name}']
        define('benchmark', split, 'Frozen readout on ' + split, subjects=[], run=command(args, outputs, split),
               cases=dict(dataset='datasets/plumes', split=split, count=COUNTS[split]),
               metrics=[dict(id=key, title=title, better='lower') for key, title in
                        [('endpoint', 'Step 16 relative error'), ('swapped', 'Error with swapped commands'),
                         ('response', 'Relative response error'), ('persistence', 'Error holding step 8 fixed')]])
    per_step = cost(cfg)
    write(root / 'design.json', dict(
        format='tuldok_matrix_v1', name='forecast', recipe='recipes/jepa', validation='benchmarks/validation',
        final='benchmarks/test', metric='endpoint', argument='{recipe}/model.safetensors', step_path='steps',
        seeds=[17, 29] if quick else [17, 29, 43, 59], convention=CONVENTION,
        ceiling_flops=str(per_step * (cfg['steps'] + WARMUP)), uncertainty=dict(unit='fit', interval_method='paired-t'),
        arms=[dict(name=name, settings=changes, flops_per_step=str(per_step), warmup_steps=WARMUP)
              for name, changes in [('blind', {}), ('action', {'conditioned': True})]]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    prepare(args.destination, args.quick)
