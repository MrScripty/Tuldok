"""Set up the CPU project with the 24 frozen W33 fits from a verified export."""
import argparse
import json
from pathlib import Path
import shutil
import sys

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from prepare_constraints import FULL
from verify import products

PLAN = HERE.parents[1]/'docs/plans/single-computer-ai-research/w40-spatial-phase.md'


def prepare(source, root):
    paths = products(source)
    code, project = root/'code', root/'project'
    root.mkdir()
    v1.initialize(project, 'Are plume forecasts displaced?', code_root='../code')
    weights = code/'weights'
    weights.mkdir(parents=True)
    for seed in FULL:
        for model in ('direct', 'jepa'):
            name = f'{model}-s{seed}'
            shutil.copyfile(paths['recipes/'+name, '']/'probes.safetensors', weights/(name+'.safetensors'))
    scripts = ['spatial_phase.py', 'constrained_readout.py', 'fit_readouts.py', 'fit_constraints.py', 'jepa.py']
    for name in scripts:
        shutil.copyfile(HERE/name, code/name)
    shutil.copyfile(SIMULATOR/'simulate.py', code/'simulate.py')
    notes = project/'notes'
    notes.mkdir(exist_ok=True)
    shutil.copyfile(PLAN, notes/'protocol.md')
    write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python=f'{sys.version_info.major}.{sys.version_info.minor}',
          packages=training_packages(False), device='cpu'))
    step = dict(command=['python', 'spatial_phase.py', '{output}'], environment='environments/cpu',
                sources=[*scripts, 'simulate.py', 'weights'], outputs=dict(errors=dict(path='phase.csv', role='file')),
                env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                resources=dict(cpu_threads=1, wall_hours=0.1, disk_gb=0.1))
    write(project/'steps/phase.json', dict(format='tuldok_definition_v1', kind='step',
          title='Separate spatial amplitude and phase errors', run=step))


def add_control(root, name):
    project = root/'project'
    script, plan, title = {
        'alignment': ('align_plumes.py', 'w40-translation.md', 'Measure the best possible global displacement'),
        'fixed': ('fixed_shift.py', 'w40-fixed.md', 'Transfer a frozen displacement across families'),
    }[name]
    shutil.copyfile(HERE/script, root/'code'/script)
    step = json.loads((project/'steps/phase.json').read_bytes())['run']
    step['sources'].append(script)
    step.update(command=['python', script, '{output}'], outputs=dict(errors=dict(path=name+'.csv', role='file')))
    write(project/f'steps/{name}.json', dict(format='tuldok_definition_v1', kind='step',
          title=title, run=step))
    with (project/'notes/protocol.md').open('a') as note:
        note.write('\n'+PLAN.with_name(plan).read_text())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--controls', action='store_true', help='include both later displacement tests')
    args = parser.parse_args()
    prepare(args.source, args.destination)
    if args.controls:
        add_control(args.destination, 'alignment')
        add_control(args.destination, 'fixed')
