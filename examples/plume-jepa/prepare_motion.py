"""Copy all 24 frozen W33 models into a local CPU study of command-dependent displacement."""
import argparse
import json
from pathlib import Path
import shutil
import sys

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from prepare_constraints import FULL
from verify import products


def prepare(source, root):
    paths = products(source)
    root.mkdir()
    project, code = root/'project', root/'code'
    v1.initialize(project, 'Does the plume lag the steering command?', code_root='../code')
    weights = code/'weights'
    weights.mkdir(parents=True)
    for seed in FULL:
        for arm in ('direct', 'jepa'):
            name = f'{arm}-s{seed}'
            shutil.copyfile(paths['recipes/'+name, '']/'probes.safetensors', weights/(name+'.safetensors'))
    scripts = ['command_motion.py', 'constrained_readout.py', 'fit_readouts.py', 'fit_constraints.py', 'jepa.py']
    for name in scripts:
        shutil.copyfile(HERE/name, code/name)
    shutil.copyfile(SIMULATOR/'simulate.py', code/'simulate.py')
    (project/'notes').mkdir(exist_ok=True)
    protocol = HERE.parents[1]/'docs/plans/single-computer-ai-research/w41-command-motion.md'
    shutil.copyfile(protocol, project/'notes/protocol.md')
    write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python=f'{sys.version_info.major}.{sys.version_info.minor}',
          packages=training_packages(False), device='cpu'))
    step = dict(command=['python', 'command_motion.py', '{output}'], environment='environments/cpu',
                sources=[*scripts, 'simulate.py', 'weights'], outputs=dict(scores=dict(path='motion.csv', role='file')),
                env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                resources=dict(cpu_threads=1, wall_hours=.1, disk_gb=.1))
    write(project/'steps/motion.json', dict(format='tuldok_definition_v1', kind='step',
          title='Calibrate along and across commands and score new families', run=step))


def transfer(source, root, six, twelve):
    from spatial_access import COHORTS
    project, code = root/'project', root/'code'
    weights = products(source)
    for seed in FULL:
        for arm in ('direct', 'jepa'):
            name = f'{arm}-s{seed}'
            original = weights['recipes/'+name, '']/'probes.safetensors'
            if original.read_bytes() != (code/'weights'/(name+'.safetensors')).read_bytes():
                raise ValueError('Use the W33 export that supplied the original motion project.')
    (code/'original').mkdir()
    for cohort, folder in [('six', six), ('twelve', twelve)]:
        paths = products(folder)
        for seed in COHORTS[cohort]:
            for arm in ('direct', 'jepa'):
                path = paths[f'recipes/{arm}-s{seed}', '']/'probe.safetensors'
                shutil.copyfile(path, code/'original'/f'{cohort}-{arm}-{seed}.safetensors')
    shutil.copyfile(HERE/'transfer_motion.py', code/'transfer_motion.py')
    run = json.loads((project/'steps/motion.json').read_bytes())['run']
    run['sources'].remove('weights')
    run['sources'].extend(['original', 'transfer_motion.py'])
    run.update(command=['python', 'transfer_motion.py', '{inputs.motion}', '{output}'],
               inputs={'motion': {'from': 'steps/motion', 'output': 'scores'}},
               outputs=dict(scores=dict(path='transfer.csv', role='file')))
    write(project/'steps/transfer.json', dict(format='tuldok_definition_v1', kind='step',
          title='Transfer the displacement correction to earlier trained pairs', run=run))
    with (project/'notes/protocol.md').open('a') as note:
        note.write('\n'+(HERE.parents[1]/'docs/plans/single-computer-ai-research/w41-original-pairs.md').read_text())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--transfer', type=Path, nargs=2, metavar=('SIX', 'TWELVE'),
                        help='extend the existing project with the W17 and W19 exports')
    args = parser.parse_args()
    if args.transfer:
        transfer(args.source, args.destination, *args.transfer)
    else:
        prepare(args.source, args.destination)
