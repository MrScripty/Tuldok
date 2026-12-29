"""Prepare a stand-alone equal-shift study or extend a private copy of the motion project."""
import argparse
import json
from pathlib import Path
import shutil
import sys

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from spatial_access import COHORTS, products


def prepare(six, twelve, root, extend):
    project, code = root/'project', root/'code'
    sources = {file: HERE/file for file in ['jepa.py', 'fit_readouts.py', 'fit_constraints.py', 'constrained_readout.py']}
    sources['simulate.py'] = SIMULATOR/'simulate.py'
    for cohort, folder in [('six', six), ('twelve', twelve)]:
        paths = products(folder)
        for seed in COHORTS[cohort]:
            for arm in ('direct', 'jepa'):
                path = paths[f'recipes/{arm}-s{seed}', '']/'probe.safetensors'
                sources[f'original/{cohort}-{arm}-{seed}.safetensors'] = path
    if extend:
        if json.loads((project/'tuldok.json').read_bytes())['code_root'] != '../code':
            raise ValueError('Use a clone of the motion project.')
        for name, source in sources.items():
            if source.read_bytes() != (code/name).read_bytes():
                raise ValueError(f'Existing input does not match {name}.')
    else:
        root.mkdir()
        v1.initialize(project, 'Does the gain persist at the same displacement?', code_root='../code')
        (code/'original').mkdir(parents=True)
        for name, source in sources.items():
            shutil.copyfile(source, code/name)
        write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
              title='CPU PyTorch', python=f'{sys.version_info.major}.{sys.version_info.minor}',
              packages=training_packages(False), device='cpu'))
    (project/'notes').mkdir(exist_ok=True)
    protocol = HERE.parents[1]/'docs/plans/single-computer-ai-research/w42-equal-motion.md'
    for destination, source in [(code/'equal_motion.py', HERE/'equal_motion.py'), (project/'notes/equal.md', protocol)]:
        with destination.open('xb') as stream:
            stream.write(source.read_bytes())
    step = dict(command=['python', 'equal_motion.py', '{output}'], environment='environments/cpu',
                sources=['equal_motion.py', 'original', *(n for n in sources if '/' not in n)],
                outputs=dict(scores=dict(path='equal.csv', role='file')),
                env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                resources=dict(cpu_threads=1, wall_hours=.1, disk_gb=.1))
    write(project/'steps/equal.json', dict(format='tuldok_definition_v1', kind='step',
          title='Apply each displacement to both sets of forecasts', run=step))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('six', 'twelve', 'destination'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--extend', action='store_true', help='add the step to a trusted local motion project clone')
    args = parser.parse_args()
    prepare(args.six, args.twelve, args.destination, args.extend)
