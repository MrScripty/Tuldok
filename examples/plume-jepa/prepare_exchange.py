"""Build a portable analysis project from the original M10 paired and scaled checkpoints."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys

import numpy as np

from prepare_commands import FULL
from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write


def prepare(source, destination, quick, offset):
    destination.mkdir()
    code = destination / 'code'
    project = destination / 'project'
    v1.initialize(project, 'Which JEPA component carries the response change?', code_root='../code')
    weights = code / 'weights'
    weights.mkdir(parents=True)
    expected = {}
    for seed in FULL[:2] if quick else FULL:
        expected[seed] = {}
        for arm in ('paired', 'scaled'):
            stem = source / str(seed) / f'{arm}-687'
            shutil.copyfile(stem.with_suffix('.safetensors'), weights / f'{seed}-{arm}.safetensors')
            with np.load(stem.with_suffix('.npz')) as archive:
                expected[seed][arm] = {d: hashlib.sha256(archive[d].astype('<f8').tobytes()).hexdigest()
                                       for d in ('ordinary', 'sharp')}
    write(weights / 'original.json', expected)
    for path in (HERE / 'exchange.py', HERE / 'jepa.py', SIMULATOR / 'simulate.py'):
        shutil.copyfile(path, code / path.name)
    shutil.copytree(HERE.parents[1]/'tuldok_log', code/'tuldok_log',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python=f'{sys.version_info.major}.{sys.version_info.minor}', packages=training_packages(False), device='cpu'))
    step = dict(command=['python', 'exchange.py', 'quick' if quick else 'full', '{output}'],
                environment='environments/cpu', sources=['exchange.py', 'jepa.py', 'simulate.py', 'weights', 'tuldok_log'],
                outputs=dict(cases=dict(path='cases.csv', role='file')),
                env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                resources=dict(cpu_threads=1, wall_hours=0.1, disk_gb=0.1))
    write(project/'steps/exchange.json', dict(format='tuldok_definition_v1', kind='step',
          title='Exchange encoder, predictor and readout within each seed', run=step))

    if offset:
        shutil.copyfile(HERE/'offset_control.py', code/'offset_control.py')
        control = dict(step, command=['python', 'offset_control.py', '{output}'],
                       sources=[*step['sources'], 'offset_control.py'],
                       outputs=dict(scores=dict(path='offset.csv', role='file')))
        write(project/'steps/offset.json', dict(format='tuldok_definition_v1', kind='step',
              title='Test an additive offset against the full refit', run=control))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--quick', action='store_true')
    mode.add_argument('--offset', action='store_true', help='also include the exploratory intercept control')
    args = parser.parse_args()
    prepare(args.source, args.destination, args.quick, args.offset)
