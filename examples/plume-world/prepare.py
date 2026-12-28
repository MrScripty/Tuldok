"""Prepare a self-contained controlled transport project for the local research runner."""
import argparse
from importlib import metadata
import json
from pathlib import Path
import shutil
import sys

import torch

from tuldok_project import v1

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'code'))
from simulate import COUNTS  # noqa: E402
from transport import cost  # noqa: E402

METRICS = [
    ('endpoint', 'Step 48 relative L2 error'),
    ('average', 'Mean rollout relative L2 error'),
    ('teacher', 'Mean one-step relative L2 error'),
    ('mass', 'Maximum relative mass drift'),
    ('response', 'Relative error in final response to a control change'),
    ('persistence', 'Step 48 relative L2 error holding the initial field fixed'),
]


def settings(profile):
    cfg = dict(width=48, horizon=4, scatter=False, batch=6, device='cpu', precision='fp32', lr=0.004,
               seed=17, steps=1198, save_every=600)
    if profile == 'quick':
        cfg.update(width=16, batch=4, horizon=2, steps=14, save_every=8)
    elif profile in ('study', 'capacity'):
        cfg.update(width=128, horizon=12, batch=32, device='cuda', precision='bf16', steps=4998,
                   save_every=500, lr=0.002)
        if profile == 'capacity':
            cfg.update(steps=126, save_every=64)
    elif profile != 'pilot':
        raise ValueError('Choose quick, pilot, capacity or study.')
    return cfg


def write(path, doc):
    path.parent.mkdir(exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(doc, stream, indent=2)
        stream.write('\n')


def prepare(root, profile):
    cfg = settings(profile)
    cuda = cfg['device'] == 'cuda'
    packages = {name: metadata.version(name) for name in ('torch', 'numpy', 'safetensors')}
    if not cuda and '+cpu' not in packages['torch']:
        raise ValueError('Prepare CPU profiles with CPU-only PyTorch.')
    if cuda and not torch.version.cuda:
        raise ValueError('Prepare the GPU study with a CUDA build of PyTorch.')
    root.mkdir()
    project, code = root / 'project', root / 'code'
    v1.initialize(project, 'Learning local transport under controlled flow', code_root='../code')
    for src, dst in [(HERE / 'code', code), (HERE.parents[1] / 'tuldok_log', code / 'tuldok_log')]:
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))

    def define(kind, name, title, **fields):
        write(project / (kind + 's') / (name + '.json'),
              dict(format='tuldok_definition_v1', kind=kind, title=title, **fields))

    def command(argv, outputs, sources, inputs=(), *, train=False):
        job = dict(command=['python', *argv], environment='environments/python', sources=sources,
                   env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                   resources=dict(cpu_threads=1, wall_hours=8 if cuda and train else 0.1666,
                                  disk_gb=2 if cuda and train else 0.2),
                   outputs={k: dict(path=p, role=r) for k, (p, r) in outputs.items()})
        if inputs:
            job['inputs'] = {key: {'from': 'datasets/plumes', 'output': name} for key, name in inputs}
        if train:
            job['settings'] = cfg
            if cuda:
                job['resources']['gpu'] = True
                job['env']['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
                if profile == 'capacity':
                    job['resources']['wall_hours'] = 30 / 3600
        return job

    define('environment', 'python', 'Plume world', device=cfg['device'], packages=packages,
           python=f'{sys.version_info.major}.{sys.version_info.minor}')
    data = {key: (key + '.npz', 'data') for key in COUNTS}
    data['scenes'] = ('scenes.json', 'report')
    define('dataset', 'plumes', 'Paired flow trajectories', splits=COUNTS,
           run=command(['simulate.py', '{output}'], data, ['simulate.py']))
    weights = dict(model=('model.safetensors', 'weights'), log=('trace.jsonl', 'log'), report=('fit.json', 'report'))
    define('recipe', 'transport', 'Local transition rule',
           run=command(['train.py', '{inputs.data}', '{settings}', '{output}'], weights,
                       ['train.py', 'transport.py', 'tuldok_log'], [('data', 'train')], train=True))
    for split in ('validation', 'test'):
        outputs = dict(results=('results.json', 'results'), curves=('curves.npz', 'report'),
                       index=('field-index.json', 'report'), probe=('probe.json', 'report'),
                       timing=('timing.json', 'report'))
        for role in ('reference', 'predicted'):
            for i in range(2 * COUNTS[split]):
                outputs[f'{role}_{i}'] = (f'{role}-{i}.npy', 'file')
        argv = ['evaluate.py', '{inputs.data}', split, '{subject}', '{subject.name}', '{benchmark.name}', '{output}']
        define('benchmark', split, 'Open-loop forecasts on ' + split, subjects=[],
               run=command(argv, outputs, ['evaluate.py', 'transport.py'], [('data', split)]),
               cases=dict(dataset='datasets/plumes', split=split, count=COUNTS[split]),
               metrics=[dict(id=name, title=title, better='lower') for name, title in METRICS])
    per_step = cost(cfg)
    study = dict(format='tuldok_matrix_v1', name='plume', recipe='recipes/transport', validation='benchmarks/validation',
                 final='benchmarks/test', metric='endpoint', argument='{recipe}/model.safetensors', step_path='steps',
                 seeds=[17, 29, 43, 59] if cuda else [17, 29], convention='plume-dense-v1',
                 ceiling_flops=str((cfg['steps'] + 2) * per_step),
                 arms=[dict(name=name, settings=edits, flops_per_step=str(per_step), warmup_steps=2)
                       for name, edits in [('gather', {}), ('scatter', {'scatter': True})]])
    write(root / 'design.json', study)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--profile', choices=['quick', 'pilot', 'capacity', 'study'], default='quick')
    args = parser.parse_args()
    prepare(args.destination, args.profile)
