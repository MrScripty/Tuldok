"""Build a standalone CPU study from two retained sets of plume models."""
import argparse
from pathlib import Path
import shutil
import sys

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from spatial_access import COHORTS, products


def prepare(six, twelve, root):
    root.mkdir()
    code, project = root/'code', root/'project'
    v1.initialize(project, 'Do commands move material in an empty scene?', code_root='../code')
    (code/'original').mkdir(parents=True)
    for cohort, folder in [('six', six), ('twelve', twelve)]:
        source = products(folder)
        for seed in COHORTS[cohort]:
            for arm in ('direct', 'jepa'):
                path = source[f'recipes/{arm}-s{seed}', '']/'probe.safetensors'
                shutil.copyfile(path, code/'original'/f'{cohort}-{arm}-{seed}.safetensors')
    for path in [HERE/'jepa.py', SIMULATOR/'simulate.py', HERE/'empty_input.py']:
        shutil.copyfile(path, code/path.name)
    (project/'notes').mkdir(exist_ok=True)
    protocol = HERE.parents[1]/'docs/plans/single-computer-ai-research/w45-empty-input.md'
    shutil.copyfile(protocol, project/'notes/empty.md')
    write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python=f'{sys.version_info.major}.{sys.version_info.minor}',
          packages=training_packages(False), device='cpu'))
    step = dict(command=['python', 'empty_input.py', '{output}'], environment='environments/cpu',
                sources=['empty_input.py', 'jepa.py', 'simulate.py', 'original'],
                outputs=dict(scores=dict(path='empty.csv', role='file')),
                env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                resources=dict(cpu_threads=1, wall_hours=.15, disk_gb=.1))
    write(project/'steps/empty.json', dict(format='tuldok_definition_v1', kind='step',
          title='Measure response to identical commands with and without material', run=step))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('six', 'twelve', 'destination'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    prepare(args.six, args.twelve, args.destination)
