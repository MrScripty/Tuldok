"""Add the amount intervention to a trusted clone or prepare it from frozen fit exports."""
import argparse
import json
from pathlib import Path
import sys

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from spatial_access import COHORTS, products


def copy(source, dest):
    with dest.open('xb') as out:
        out.write(source.read_bytes())


def prepare(six, twelve, root, extend=False):
    project, code = root/'project', root/'code'
    files = {'jepa.py': HERE/'jepa.py', 'simulate.py': SIMULATOR/'simulate.py'}
    for cohort, folder in [('six', six), ('twelve', twelve)]:
        runs = products(folder)
        for seed in COHORTS[cohort]:
            for arm in ('direct', 'jepa'):
                target = f'original/{cohort}-{arm}-{seed}.safetensors'
                files[target] = runs[f'recipes/{arm}-s{seed}', '']/'probe.safetensors'
    if extend:
        if json.loads((project/'tuldok.json').read_bytes())['code_root'] != '../code':
            raise ValueError('Expected a trusted local study clone.')
        for name, source in files.items():
            if source.read_bytes() != (code/name).read_bytes():
                raise ValueError(f'Unexpected input {name}.')
    else:
        root.mkdir()
        v1.initialize(project, 'How does material amount affect command response?', code_root='../code')
        (code/'original').mkdir(parents=True)
        for name, source in files.items():
            copy(source, code/name)
        write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
              title='CPU PyTorch', python=f'{sys.version_info.major}.{sys.version_info.minor}',
              packages=training_packages(False), device='cpu'))

    (project/'notes').mkdir(exist_ok=True)
    copy(HERE.parents[1]/'docs/plans/single-computer-ai-research/w46-material-response.md', project/'notes/amount.md')
    copy(HERE/'material_response.py', code/'material_response.py')
    step = dict(command=['python', 'material_response.py', '{output}'], environment='environments/cpu',
                sources=['material_response.py', 'jepa.py', 'simulate.py', 'original'],
                outputs=dict(scores=dict(path='amount.csv', role='file')),
                env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                resources=dict(cpu_threads=1, wall_hours=.2, disk_gb=.1))
    write(project/'steps/amount.json', dict(format='tuldok_definition_v1', kind='step',
          title='Cross material amount and observed shape at fixed commands', run=step))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('six', 'twelve', 'destination'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--extend', action='store_true', help='add to a trusted W45 clone')
    args = parser.parse_args()
    prepare(args.six, args.twelve, args.destination, args.extend)
