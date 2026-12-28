"""Write an offline Tuldok project from the current Python environment. No training or device probes."""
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
from corpus import CASES, collect  # noqa: E402
from model import convention, cost  # noqa: E402


def settings(profile):
    cfg = dict(width=512, layers=16, heads=8, context=128, window=0, batch=2, precision='fp32', threads=4,
               seed=17, device='cpu', steps=46, lr=0.0004, dropout=0.1, save_every=24)
    if profile == 'quick':
        cfg.update(width=96, layers=3, heads=3, precision='bf16', steps=14, save_every=8, threads=1)
    elif profile == 'study':
        cfg.update(context=512, batch=8, precision='bf16', device='cuda', steps=4094, save_every=512)
    elif profile == 'reference':
        # Repeated four-thread CPU backward passes diverged on the reference host.
        cfg['threads'] = 1
    else:
        raise ValueError('Choose quick, reference or study.')
    return cfg


def write(path, data):
    path.parent.mkdir(exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')


def prepare(root, profile, *, recompute_blocks=False, fit_seconds=None, effective_updates=False):
    cfg = settings(profile)
    if type(recompute_blocks) is not bool:
        raise ValueError('Choose true or false for recompute_blocks.')
    if recompute_blocks:
        cfg['recompute_blocks'] = True
    gpu = cfg['device'] == 'cuda'
    fit_hours = 8 if gpu else 0.1666
    if fit_seconds is not None:
        if type(fit_seconds) is not int or not 1 <= fit_seconds <= fit_hours * 3600:
            raise ValueError(f'Choose a fit limit of 1 to {int(fit_hours * 3600)} whole seconds.')
        fit_hours = fit_seconds / 3600
    if type(effective_updates) is not bool:
        raise ValueError('Choose true or false for effective_updates.')
    packages = {name: metadata.version(name) for name in ('numpy', 'safetensors', 'torch')}
    if not gpu and not packages['torch'].endswith('+cpu'):
        raise ValueError('Prepare CPU profiles with CPU-only PyTorch.')
    if gpu and not torch.version.cuda:
        raise ValueError('Prepare the GPU study with a CUDA build of PyTorch.')
    records, _ = collect()
    root.mkdir()
    project, code = root / 'project', root / 'code'
    v1.initialize(project, 'Attention span in Python source', code_root='../code')
    ignored = ('__pycache__', '*.pyc')
    shutil.copytree(HERE / 'code', code, ignore=shutil.ignore_patterns(*ignored))
    # The offline reader supplies its own probes. Keep them out of the pinned training inputs.
    shutil.copytree(HERE.parents[1] / 'tuldok_log', code / 'tuldok_log',
                    ignore=shutil.ignore_patterns(*ignored, 'probes.py'))
    write(code / 'manifest.json', records)

    def definition(kind, name, title, **fields):
        write(project / (kind + 's') / (name + '.json'),
              dict(format='tuldok_definition_v1', kind=kind, title=title, **fields))

    training_gb = {'quick': 0.1, 'reference': 1.6, 'study': 3}[profile]

    def command(argv, outputs, sources, *, split=None, train=False):
        run = dict(command=['python', *argv], environment='environments/python', sources=sources,
                   resources=dict(cpu_threads=cfg['threads'] if train else 4, disk_gb=training_gb if train else 0.1,
                                  wall_hours=fit_hours if train else 0.1666),
                   outputs={k: dict(path=path, role=role) for k, (path, role) in outputs.items()})
        threads = str(run['resources']['cpu_threads'])
        run['env'] = dict(OMP_NUM_THREADS=threads, MKL_NUM_THREADS=threads, OPENBLAS_NUM_THREADS='1')
        if split:
            run['inputs'] = dict(data={'from': 'datasets/python', 'output': split})
        if train:
            run['settings'] = cfg
            if gpu:
                run['resources']['gpu'] = True
                run['env']['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
        return run

    definition('environment', 'python', 'Study interpreter', device=cfg['device'], packages=packages,
               python=f'{sys.version_info.major}.{sys.version_info.minor}')
    outputs = dict(train=('train.bin', 'data'), validation=('validation.npz', 'data'), test=('test.npz', 'data'))
    pack = ['corpus.py', 'manifest.json', '{output}']
    if gpu:
        pack.extend(['--length', str(cfg['context'])])
    definition('dataset', 'python', 'Pinned CPython sources',
               run=command(pack, outputs, ['corpus.py', 'manifest.json']))
    products = dict(weights=('model.safetensors', 'weights'), trace=('trace.jsonl', 'log'), report=('fit.json', 'report'))
    definition('recipe', 'decoder', 'Causal byte decoder',
               run=command(['train.py', '{inputs.data}', '{settings}', '{output}'], products,
                           ['train.py', 'model.py', 'corpus.py', 'tuldok_log'], split='train', train=True))
    for split in ('validation', 'test'):
        evaluation = command(['evaluate.py', '{inputs.data}', '{subject}', '{subject.name}', '{benchmark.name}',
                              '{output}'], dict(results=('results.json', 'results'), sample=('sample.json', 'report')),
                             ['evaluate.py', 'model.py', 'corpus.py'], split=split)
        definition('benchmark', split, f'Python {split} cases', subjects=[],
                   metrics=[dict(id='nll', title='Next-byte negative log likelihood', units='nats', better='lower')],
                   cases=dict(dataset='datasets/python', split=split, count=CASES), run=evaluation)
    per_step = cost(cfg)
    design = dict(format='tuldok_matrix_v1', name='span', recipe='recipes/decoder', validation='benchmarks/validation',
                  final='benchmarks/test', metric='nll', argument='{recipe}/model.safetensors',
                  seeds=[17, 29, 43, 59] if gpu else [17, 29], convention=convention(cfg), step_path='steps',
                  ceiling_flops=str((cfg['steps'] + 2) * per_step),
                  arms=[dict(name=tag, settings=edits, flops_per_step=str(per_step), warmup_steps=2)
                        for tag, edits in [('full', {}), ('local', dict(window=cfg['context'] // 4))]])
    if effective_updates:
        design['recovery'] = 'effective-updates'
    write(root / 'design.json', design)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--profile', choices=['quick', 'reference', 'study'], default='quick')
    parser.add_argument('--fit-seconds', type=int, help='tighten the time limit on each training attempt')
    parser.add_argument('--effective-updates', action='store_true',
                        help='compare verified checkpoint prefixes and continuations at matched update counts')
    parser.add_argument('--recompute-blocks', action='store_true',
                        help='Save activation memory by repeating each block forward during backward. '
                             'Increases the compute budget at the same update count.')
    args = parser.parse_args()
    prepare(args.destination, args.profile, recompute_blocks=args.recompute_blocks,
            fit_seconds=args.fit_seconds, effective_updates=args.effective_updates)
