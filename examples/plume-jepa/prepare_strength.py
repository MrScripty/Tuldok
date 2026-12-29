"""Create a steering experiment or add it to a trusted local clone of the prior study."""
import argparse
import json
from pathlib import Path
import shutil
import sys

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from spatial_access import COHORTS, products


def prepare(six, twelve, root, extend):
    project, code = root/'project', root/'code'
    files = {'jepa.py': HERE/'jepa.py', 'simulate.py': SIMULATOR/'simulate.py'}
    for cohort, folder in [('six', six), ('twelve', twelve)]:
        runs = products(folder)
        for seed in COHORTS[cohort]:
            for arm in ('direct', 'jepa'):
                path = runs[f'recipes/{arm}-s{seed}', '']/'probe.safetensors'
                files[f'original/{cohort}-{arm}-{seed}.safetensors'] = path
    if extend:
        if json.loads((project/'tuldok.json').read_bytes())['code_root'] != '../code':
            raise ValueError('Expected a trusted local study clone.')
        for name, source in files.items():
            if source.read_bytes() != (code/name).read_bytes():
                raise ValueError(f'Input changed for {name}.')
    else:
        root.mkdir()
        v1.initialize(project, 'Do forecasts follow weaker steering?', code_root='../code')
        (code/'original').mkdir(parents=True)
        for name, source in files.items():
            shutil.copyfile(source, code/name)
        write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
              title='CPU PyTorch', python=f'{sys.version_info.major}.{sys.version_info.minor}',
              packages=training_packages(False), device='cpu'))
    (project/'notes').mkdir(exist_ok=True)
    repo = HERE.parents[1]
    protocol = repo/'docs/plans/single-computer-ai-research/w43-command-strength.md'
    for dest, source in [(project/'notes/strength.md', protocol), (code/'pinned_probes.py', repo/'tuldok_log/probes.py'),
                         (code/'command_strength.py', HERE/'command_strength.py')]:
        with dest.open('xb') as stream:
            stream.write(source.read_bytes())
    step = dict(command=['python', 'command_strength.py', '{output}'], environment='environments/cpu',
                sources=['command_strength.py', 'jepa.py', 'simulate.py', 'original', 'pinned_probes.py'],
                outputs=dict(scores=dict(path='strength.csv', role='file')),
                env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                resources=dict(cpu_threads=1, wall_hours=.15, disk_gb=.1))
    write(project/'steps/strength.json', dict(format='tuldok_definition_v1', kind='step',
          title='Vary steering while preserving the observed plume', run=step))


def add_scale(root):
    project, code = root/'project', root/'code'
    step = json.loads((project/'steps/strength.json').read_bytes())['run']
    for dest, path in [(code/'response_scale.py', HERE/'response_scale.py'),
                       (project/'notes/scale.md', HERE.parents[1]/'docs/plans/single-computer-ai-research/w43-response-scale.md')]:
        with dest.open('xb') as out:
            out.write(path.read_bytes())
    step['sources'].remove('original')
    step['sources'].append('response_scale.py')
    step.update(command=['python', 'response_scale.py', '{inputs.parent}', '{output}'],
                inputs={'parent': {'from': 'steps/strength', 'output': 'scores'}},
                outputs=dict(scores=dict(path='scale.csv', role='file')))
    step['resources']['wall_hours'] = .1
    write(project/'steps/scale.json', dict(format='tuldok_definition_v1', kind='step',
          title='Diagnose response length and direction without refitting', run=step))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('six', 'twelve', 'destination'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--extend', action='store_true', help='preserve prior fits and add a new step to a clone')
    parser.add_argument('--scale', action='store_true', help='also add the subsequent length diagnostic')
    args = parser.parse_args()
    prepare(args.six, args.twelve, args.destination, args.extend)
    if args.scale:
        add_scale(args.destination)
