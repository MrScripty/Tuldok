"""Prepare a local analysis using a complete export of the teacher-start study."""
import argparse
from itertools import product
from pathlib import Path
import shutil

import numpy as np

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from prepare_teacher import COHORTS
from verify import products, read, require


def capture(source, frozen):
    inventory = (source/'products.json').read_bytes()
    runs = products(source)
    data = runs['datasets/plumes', '']
    seen = set()
    for split, count in [('train', 96), ('validation', 32), ('test', 64)]:
        file = data/(split+'.npz')
        with np.load(file) as panel:
            ids = panel['ids'].tolist()
            require(len(ids) == len(set(ids)) == count and not seen.intersection(ids), 'Invalid family split.')
            seen.update(ids)
        if split != 'train':
            shutil.copyfile(file, frozen/file.name)
    seeds = COHORTS['six']
    streams = set()
    for s, t in product(seeds, repeat=2):
        draws = set()
        for view in ('jepa', 'center'):
            name = f'{view}-s{s}-t{t}'
            recipe = runs['recipes/'+name, '']
            fit = read(recipe/'fit.json')
            cfg = fit['config']
            require((cfg['seed'], cfg['teacher_seed'], cfg['objective'], cfg['stream'], fit['steps'])
                    == (s, t, view, 97, 687), 'Unexpected teacher-start configuration.')
            draws.add(fit['initial_sha256'])
            streams.add(fit['windows_sha256'])
            shutil.copyfile(recipe/'probe.safetensors', frozen/(name+'.safetensors'))
        require(len(draws) == 1, 'Teacher views must share the initial weights.')
    require(len(streams) == 1, 'Training windows changed.')
    require(products(source) == runs and (source/'products.json').read_bytes() == inventory, 'Export changed.')
    (frozen/'teacher-products.json').write_bytes(inventory)
    write(frozen/'seeds.json', seeds)


def prepare(root, source):
    root.mkdir()
    code, project = root/'code', root/'project'
    frozen = code/'frozen'
    frozen.mkdir(parents=True)
    capture(source, frozen)
    shutil.copyfile(SIMULATOR/'simulate.py', code/'simulate.py')
    for name in ('jepa.py', 'fit_readouts.py', 'command_access.py'):
        shutil.copyfile(HERE/name, code/name)
    v1.initialize(project, 'JEPA · Where does the teacher mismatch hurt?', code_root='../code')
    (project/'notes').mkdir(exist_ok=True)
    shutil.copyfile(HERE.parents[1]/'docs/plans/single-computer-ai-research/w68-command-access.md',
                    project/'notes/protocol.md')
    write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python='3.12', packages=training_packages(False), device='cpu'))
    run = dict(environment='environments/cpu', command=['python', 'command_access.py', 'frozen', '{output}'],
               sources=['command_access.py', 'jepa.py', 'fit_readouts.py', 'simulate.py', 'frozen'],
               env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
               resources=dict(cpu_threads=1, wall_hours=.15, disk_gb=.25),
               outputs={k: dict(path=k+ext, role='file') for k, ext in
                        [('errors', '.npz'), ('cells', '.csv'), ('effects', '.csv')]})
    write(project/'steps/access.json', dict(format='tuldok_definition_v1', kind='step',
          title='Exchange command access on frozen features', run=run))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('source', type=Path)
    prepare(**vars(parser.parse_args()))
