"""Prepare the W70 matched-size analysis from two verified readout exports."""
import argparse
from hashlib import sha256
from importlib import metadata
import json
from pathlib import Path
import shutil
import sys

import numpy as np

from case_overlap import PANELS
from six_subsets import errors
from tuldok_project import saved_products, v1


def differences(cohort, load):
    first, seeds, _ = PANELS[cohort]
    gaps = []
    for seed in seeds:
        draws, arms = set(), {}
        for arm, steps in [('direct', 698), ('jepa', 687)]:
            name = f'{arm}-s{seed}'
            fit = load('recipes/'+name, '', 'fit.json')
            cfg = fit['config']
            if (cfg['seed'], cfg['objective'], fit['steps']) != (seed, arm, steps):
                raise ValueError(f'Unexpected fit for {name}')
            draws.add((fit['initial_sha256'], fit['prefix_sha256']))
            arms[arm] = errors(load('benchmarks/test', name, 'results.json'), name, first)
        if len(draws) != 1:
            raise ValueError(f'Unpaired initial state or sampling prefix at {seed}')
        gaps.append(100*(arms['jepa']-arms['direct']))
    return np.stack(gaps)


def paired(directory, cohort, inputs):
    manifest = directory/'products.json'
    raw = manifest.read_bytes()
    inventory = saved_products.verify(directory)
    runs = {(p['reference'], p['subject']): p for p in inventory['products']}
    if len(runs) != len(inventory['products']):
        raise ValueError('Duplicate active subject')
    selected = set()

    def load(ref, subject, name):
        p = runs[ref, subject]
        if p['scratch'] or p['adopted'] or p['run_id'] in selected:
            raise ValueError('Expected distinct committed runs')
        selected.add(p['run_id'])
        return json.loads((directory/p['run_id']/name).read_bytes())

    values = differences(cohort, load)
    if saved_products.verify(directory) != inventory or manifest.read_bytes() != raw:
        raise ValueError('Export changed during preparation')
    (inputs/(cohort+'-products.json')).write_bytes(raw)
    print(cohort, sha256(raw).hexdigest(), len(selected), 'source runs')
    return values


def prepare(root, six, twelve):
    root.mkdir()
    project, code = root/'project', root/'code'
    inputs = code/'inputs'
    inputs.mkdir(parents=True)
    np.savez(inputs/'paired.npz', six=paired(six, 'six', inputs), twelve=paired(twelve, 'twelve', inputs),
             six_seeds=PANELS['six'][1], twelve_seeds=PANELS['twelve'][1], first_twelve=PANELS['twelve'][0])
    script = 'six_subsets.py'
    shutil.copyfile(Path(__file__).with_name(script), code/script)
    v1.initialize(project, 'JEPA · Does the reversal survive six pairs?', code_root='../code')
    env = dict(format='tuldok_definition_v1', kind='environment', title='CPU NumPy', device='cpu',
               packages={'numpy': metadata.version('numpy')}, python=f'{sys.version_info.major}.{sys.version_info.minor}')
    run = dict(command=['python', script, 'inputs', '{output}'], environment='environments/python',
               sources=[script, 'inputs'], env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
               resources=dict(cpu_threads=1, wall_hours=0.05, disk_gb=0.1),
               outputs=dict(report=dict(path='report.json', role='report'),
                            subsets=dict(path='subsets.csv', role='data'), families=dict(path='families.csv', role='data')))
    step = dict(format='tuldok_definition_v1', kind='step', title='Score all 924 choices of six pairs', run=run)
    for path, record in [('environments/python.json', env), ('steps/subsets.json', step)]:
        target = project/path
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(record, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'six', 'twelve'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    prepare(args.root, args.six, args.twelve)
