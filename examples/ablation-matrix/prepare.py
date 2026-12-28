"""Create a new standalone project. Run from the Tuldok checkout with PYTHONPATH=$PWD."""
from importlib import metadata
import json
from pathlib import Path
import shutil
import sys

from tuldok_project import v1

HERE = Path(__file__).resolve().parent
resources = dict(cpu_threads=1, wall_hours=0.05)


def prepare(root):
    packages = {name: metadata.version(name) for name in ('torch', 'numpy')}
    if not packages['torch'].endswith('+cpu'):
        raise SystemExit('Choose a CPU-only PyTorch build.')
    root.mkdir()
    project = root / 'project'
    v1.initialize(project, 'Matched nonlinear regressors', code_root='../code')
    shutil.copyfile(HERE / 'design.json', root / 'design.json')
    shutil.copytree(HERE / 'code', root / 'code', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(HERE.parents[1] / 'tuldok_log', root / 'code/tuldok_log', ignore=shutil.ignore_patterns('__pycache__'))

    def write(kind, name, title, **fields):
        path = project / (kind + 's') / (name + '.json')
        path.parent.mkdir(exist_ok=True)
        document = dict(format='tuldok_definition_v1', kind=kind, title=title, **fields)
        with path.open('x', encoding='utf-8') as stream:
            json.dump(document, stream, indent=2)
            stream.write('\n')

    def step(command, outputs, sources, **extra):
        return dict(command=['python', *command], environment='environments/cpu', resources=resources,
                    outputs=outputs, sources=sources, **extra)

    def inputs(split):
        return dict(data={'from': 'datasets/curves', 'output': split})

    write('environment', 'cpu', 'CPU PyTorch', python=f'{sys.version_info.major}.{sys.version_info.minor}',
          device='cpu', packages=packages)
    splits = dict(train=1024, validation=128, test=128)
    data = {s: dict(path=s + '.npz', role='data') for s in splits}
    write('dataset', 'curves', 'Gaussian samples', splits=splits, run=step(['data.py', '{output}'], data, ['data.py']))
    trainer = step(['train.py', '{inputs.data}', '{settings}', '{output}'],
                   dict(weights=dict(path='model.npz', role='weights')), ['train.py', 'tuldok_log'],
                   inputs=inputs('train'), settings=dict(seed=0, width=16, activation='tanh', steps=62))
    write('recipe', 'template', 'One hidden layer', run=trainer)
    for name, split in [('dev', 'validation'), ('test', 'test')]:
        evaluator = step(['evaluate.py', '{inputs.data}', split, '{subject}', '{subject.name}',
                          '{benchmark.name}', '{output}'], dict(results=dict(path='results.json', role='results')),
                         ['evaluate.py'], inputs=inputs(split))
        write('benchmark', name, 'Absolute error on ' + split, run=evaluator,
              subjects=[], metrics=[dict(id='mae', title='Absolute error', better='lower')],
              cases=dict(dataset='datasets/curves', split=split, count=splits[split]))


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
