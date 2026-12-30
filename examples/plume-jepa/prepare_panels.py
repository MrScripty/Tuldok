"""Build a Tuldok analysis from the two complete teacher study product exports."""
import argparse
from pathlib import Path
import shutil

import numpy as np

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from spatial_access import COHORTS, products, require
from verify import read


def capture(source, cohort, frozen):
    inventory = (source/'products.json').read_bytes()
    runs = products(source)
    data = runs['datasets/plumes', '']
    occupied = set()
    for split, count in [('train', 96), ('validation', 32), ('test', 64)]:
        with np.load(data/(split+'.npz')) as panel:
            ids = set(panel['ids'].tolist())
            require(len(ids) == count == len(panel['ids']) and not occupied.intersection(ids),
                    'Unexpected or repeated plume family.')
            occupied.update(ids)
        if split != 'train':
            shutil.copyfile(data/(split+'.npz'), frozen/f'{cohort}-{split}.npz')
    for seed in COHORTS[cohort]:
        pairs = set()
        for arm in ('direct', 'jepa', 'radial', 'center'):
            name = f'{arm}-s{seed}'
            recipe = runs['recipes/'+name, '']
            fit = read(recipe/'fit.json')
            require(fit['config']['seed'] == seed and fit['config']['objective'] == arm
                    and fit['steps'] == (698 if arm == 'direct' else 687), 'Unexpected training configuration.')
            pairs.add((fit['initial_sha256'], fit['prefix_sha256']))
            shutil.copyfile(recipe/'probe.safetensors', frozen/(name+'.safetensors'))
        require(len(pairs) == 1, 'Mismatched training draws.')
    require(products(source) == runs and (source/'products.json').read_bytes() == inventory, 'Export changed.')
    (frozen/f'{cohort}-products.json').write_bytes(inventory)
    return occupied


def prepare(root, six, twelve):
    root.mkdir()
    project, code = root/'project', root/'code'
    frozen = code/'frozen'
    frozen.mkdir(parents=True)
    families = capture(six, 'six', frozen)
    require(families.isdisjoint(capture(twelve, 'twelve', frozen)), 'Overlapping cohorts.')
    write(frozen/'seeds.json', COHORTS)
    shutil.copyfile(SIMULATOR/'simulate.py', code/'simulate.py')
    for name in ('jepa', 'fit_readouts', 'score_panels', 'panel_effects'):
        shutil.copyfile(HERE/(name+'.py'), code/(name+'.py'))
    v1.initialize(project, 'JEPA · Does the density gap follow the fits or the plumes?', code_root='../code')
    (project/'notes').mkdir(exist_ok=True)
    shutil.copyfile(HERE.parents[1]/'docs/plans/single-computer-ai-research/w61-panel-exchange.md',
                    project/'notes/protocol.md')
    write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python='3.12', packages=training_packages(False), device='cpu'))
    for name, title, script, sources, outputs in [
            ('cross', 'Exchange calibration and evaluation panels', 'score_panels.py',
             ['jepa.py', 'fit_readouts.py', 'simulate.py', 'frozen'], {'errors': 'errors.npz'}),
            ('effects', 'Attribute the change between cohorts', 'panel_effects.py',
             [], {'cells': 'cells.csv', 'effects': 'effects.csv', 'omissions': 'omissions.csv'})]:
        arg = 'frozen' if name == 'cross' else '{inputs.errors}'
        run = dict(environment='environments/cpu', command=['python', script, arg, '{output}'],
                   sources=[script, *sources], env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                   resources=dict(cpu_threads=1, wall_hours=.1, disk_gb=.25),
                   outputs={key: dict(path=path, role='file') for key, path in outputs.items()})
        if name == 'effects':
            run['inputs'] = {'errors': {'from': 'steps/cross', 'output': 'errors'}}
        write(project/f'steps/{name}.json', dict(format='tuldok_definition_v1', kind='step', title=title, run=run))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'six', 'twelve'):
        parser.add_argument(key, type=Path)
    prepare(**vars(parser.parse_args()))
