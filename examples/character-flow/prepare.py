"""Copy verified archives and editable Python into an offline Git project, without running training."""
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
from data import FILES, verified  # noqa: E402
from flow import cost  # noqa: E402

METRICS = [
    ('energy', 'Pooled pixel energy distance', 'lower'),
    ('mse', 'Held-out velocity squared error', 'lower'),
    ('agreement', 'Requested label agreement', 'higher'),
    ('reference', 'Held-out label agreement', 'higher'),
    ('noise_energy', 'Gaussian control energy distance', 'lower'),
    ('noise_agreement', 'Gaussian control label agreement', 'higher'),
    ('spread', 'Within-class pairwise RMS distance', 'none'),
]


def settings(profile):
    cfg = dict(width=256, depth=3, gated=False, batch=64, device='cpu', precision='fp32', lr=0.001, decay=0.99,
               seed=17, steps=1598, save_every=800)
    if profile == 'quick':
        cfg.update(width=96, depth=2, batch=32, steps=14, save_every=8)
    elif profile in ('cuda-pilot', 'study'):
        cfg.update(width=768, depth=8, batch=256, device='cuda', precision='bf16', steps=19998, save_every=1000,
                   decay=0.999, lr=0.0003)
        if profile == 'cuda-pilot':
            cfg.update(steps=2046, save_every=1024)
    elif profile != 'pilot':
        raise ValueError('Choose quick, pilot, cuda-pilot or study.')
    return cfg


def write(path, doc):
    path.parent.mkdir(exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(doc, stream, indent=2)
        stream.write('\n')


def prepare(root, cache, profile, *, fit_seconds=None, effective_updates=False):
    cfg = settings(profile)
    cuda = cfg['device'] == 'cuda'
    fit_hours = {'cuda-pilot': 120 / 3600, 'study': 8}.get(profile, 0.1666)
    if fit_seconds is not None:
        if type(fit_seconds) is not int or not 1 <= fit_seconds <= fit_hours * 3600:
            raise ValueError(f'Choose a fit limit of 1 to {int(fit_hours * 3600)} whole seconds.')
        fit_hours = fit_seconds / 3600
    if type(effective_updates) is not bool:
        raise ValueError('Choose true or false for effective_updates.')
    packages = {name: metadata.version(name) for name in ('torch', 'numpy', 'safetensors', 'pillow')}
    if not cuda and '+cpu' not in packages['torch']:
        raise ValueError('Prepare CPU profiles with CPU-only PyTorch.')
    if cuda and not torch.version.cuda:
        raise ValueError('Prepare the GPU study with a CUDA build of PyTorch.')
    archives = {}
    for name in FILES:
        with (cache / name).open('rb') as stream:
            archives[name] = verified(stream, name)
    root.mkdir()
    project, code = root / 'project', root / 'code'
    v1.initialize(project, 'Conditioning handwritten characters', code_root='../code')
    for src, dst in [(HERE / 'code', code), (HERE.parents[1] / 'tuldok_log', code / 'tuldok_log')]:
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    (code / 'source').mkdir()
    for name, raw in archives.items():
        (code / 'source' / name).write_bytes(raw)
    shutil.copyfile(HERE / 'ATTRIBUTION.md', code / 'source/ATTRIBUTION.md')

    def define(kind, name, title, **fields):
        write(project / (kind + 's') / (name + '.json'),
              dict(format='tuldok_definition_v1', kind=kind, title=title, **fields))

    def command(argv, outputs, sources, inputs=(), *, train=False):
        job = dict(command=['python', *argv], environment='environments/python', sources=sources,
                   env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                   resources=dict(cpu_threads=1, wall_hours=fit_hours if train else 0.1666,
                                  disk_gb=2 if cuda and train else 0.2),
                   outputs={k: dict(path=p, role=r) for k, (p, r) in outputs.items()})
        if inputs:
            job['inputs'] = {key: {'from': 'datasets/characters', 'output': name} for key, name in inputs}
        if train:
            job['settings'] = cfg
            if cuda:
                job['resources']['gpu'] = True
                job['env']['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
        return job

    define('environment', 'python', 'Character flow', device=cfg['device'], packages=packages,
           python=f'{sys.version_info.major}.{sys.version_info.minor}')
    data = {key: (key + '.npz', 'data') for key in ['train', 'validation', 'test', 'bank']}
    data['provenance'] = ('provenance.json', 'report')
    define('dataset', 'characters', 'Kuzushiji-MNIST', splits=dict(train=55000, validation=5000, test=10000),
           run=command(['data.py', 'source', '{output}'], data, ['data.py', 'source']))
    weights = dict(ema=('ema.safetensors', 'weights'), raw=('raw.safetensors', 'weights'),
                   log=('trace.jsonl', 'log'), report=('fit.json', 'report'))
    define('recipe', 'flow', 'Conditional velocity field',
           run=command(['train.py', '{inputs.data}', '{settings}', '{output}'], weights,
                       ['train.py', 'flow.py', 'tuldok_log'], [('data', 'train')], train=True))
    outputs = dict(results=('results.json', 'results'), samples=('samples.png', 'file'),
                   trajectory=('trajectory.png', 'file'), observations=('observations.npz', 'report'),
                   timing=('sampling.json', 'report'))
    for split in ('validation', 'test'):
        argv = ['evaluate.py', '{inputs.data}', '{inputs.bank}', split, '{subject}', '{subject.name}',
                '{benchmark.name}', '{output}']
        define('benchmark', split, 'Generated characters on ' + split, subjects=[],
               run=command(argv, outputs, ['evaluate.py', 'flow.py'], [('data', split), ('bank', 'bank')]),
               cases=dict(dataset='datasets/characters', split=split, count=10),
               metrics=[dict(id=name, title=title, better=better)
                        for name, title, better in METRICS])
    per_step = cost(cfg)
    study = dict(format='tuldok_matrix_v1', name='chars', recipe='recipes/flow', validation='benchmarks/validation',
                 final='benchmarks/test', metric='energy', argument='{recipe}/ema.safetensors', step_path='steps',
                 seeds=[17, 29, 43, 59] if profile == 'study' else [17, 29], convention='flow-dense-v1',
                 ceiling_flops=str((cfg['steps'] + 2) * per_step),
                 arms=[dict(name=name, settings=edits, flops_per_step=str(per_step), warmup_steps=2)
                       for name, edits in [('add', {}), ('gate', {'gated': True})]])
    if effective_updates:
        study['recovery'] = 'effective-updates'
    write(root / 'design.json', study)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--profile', choices=['quick', 'pilot', 'cuda-pilot', 'study'], default='quick')
    parser.add_argument('--fit-seconds', type=int, help='tighten the wall limit for each training attempt')
    parser.add_argument('--effective-updates', action='store_true',
                        help='allow recovered fits at equal retained updates, including the original warmup')
    args = parser.parse_args()
    prepare(args.destination, args.cache, args.profile,
            fit_seconds=args.fit_seconds, effective_updates=args.effective_updates)
