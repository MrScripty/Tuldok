"""Add a fresh test panel and benchmark to a separate clone of the plume readout replication."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def read(project, ref):
    return json.loads((project/(ref+'.json')).read_bytes())


def setup(root):
    project = root/'project'
    original = read(project, 'benchmarks/test')
    size = len(original['subjects'])
    if size not in (4, 24):
        raise ValueError('Expected four quick or 24 full replication subjects.')
    profile, count = {4: ('quick', 4), 24: ('full', 96)}[size]
    sources = ['component_probe.py', 'simulate.py', 'fit_readouts.py', 'jepa.py']
    shared = dict(environment='environments/python', sources=sources, env=original['run']['env'],
                  resources=original['run']['resources'])
    data = dict(format='tuldok_definition_v1', kind='dataset', title='New paired test scenes',
                splits=dict(test=count), run=dict(
                    command=['python', 'component_probe.py', 'panel', '{inputs.history}', profile, '{output}'],
                    inputs=dict(history={'from': 'datasets/plumes', 'output': 'scenes'}),
                    outputs=dict(test=dict(path='test.npz', role='data'), scenes=dict(path='scenes.json', role='report')),
                    **shared))
    metrics = [dict(id=width+'_'+method, title=f'{width.title()} relative error ({method})', better='lower')
               for width in ('ordinary', 'sharp') for method in ('raw', 'clipped', 'components', 'density')]
    inputs = dict(data={'from': 'datasets/fronts', 'output': 'test'},
                  calibration={'from': 'datasets/plumes', 'output': 'validation'})
    run = dict(command=['python', 'component_probe.py', 'score', '{inputs.data}', '{inputs.calibration}',
                        '{subject}', '{subject.name}', '{benchmark.name}', '{output}'],
               inputs=inputs, outputs=original['run']['outputs'], **shared)
    benchmark = dict(format='tuldok_definition_v1', kind='benchmark', title='Gradient readout controls',
                     subjects=original['subjects'], cases=dict(dataset='datasets/fronts', split='test', count=count),
                     run=run, metrics=metrics, summary=dict(group_by=['future']))
    files = {root/'code/component_probe.py': Path(__file__).with_name('component_probe.py').read_bytes(),
             project/'datasets/fronts.json': (json.dumps(data, indent=2)+'\n').encode(),
             project/'benchmarks/fronts.json': (json.dumps(benchmark, indent=2)+'\n').encode()}
    if any(path.exists() for path in files):
        raise ValueError('Use a separate clean clone of the original readout project.')
    for path, content in files.items():
        with path.open('xb') as target:
            target.write(content)


def adopt(project, copy, apply):
    """Use Tuldok to verify and copy every declared file from the original products."""
    args = [sys.executable, '-m', 'tuldok_project', 'adopt', str(project), '--from-products', str(copy), '--json']
    if not apply:
        args.append('--dry-run')
    subjects = read(project, 'benchmarks/fronts')['subjects']
    for ref in ['datasets/plumes', *(s['recipe'] for s in subjects)]:
        for output in read(project, ref)['run']['outputs'].values():
            path = output['path']
            args.extend(['--take', ref, path, ref, path])
    subprocess.run(args, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clone', type=Path)
    parser.add_argument('--products', type=Path, help='preview the original outputs to import')
    parser.add_argument('--apply', action='store_true', help='copy the verified products')
    args = parser.parse_args()
    if args.products:
        adopt(args.clone/'project', args.products, args.apply)
    elif args.apply:
        parser.error('--apply requires --products')
    else:
        setup(args.clone)
