"""Create a portable two-step study from W17 and W19 product exports."""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil

import numpy as np

from prepare_readouts import HERE, SIMULATOR, training_packages, v1, write
from simulate import setup
from spatial_access import COHORTS, products, require
from verify import read


def capture(directory, cohort, target):
    inventory = directory/'products.json'
    original = inventory.read_bytes()
    runs = products(directory)
    order = np.random.default_rng(741).permutation(120)
    if cohort == 'six':
        expected = {('plumes', 'train'): order[:96], ('plumes', 'validation'): order[96:108],
                    ('plumes', 'test'): np.arange(120, 168), ('panel', 'train'): np.arange(4_000_000, 4_000_032),
                    ('panel', 'test'): np.arange(5_000_000, 5_000_064)}
    else:
        expected = {('plumes', 'train'): np.arange(6_000_000, 6_000_096),
                    ('plumes', 'validation'): np.arange(7_000_000, 7_000_032),
                    ('plumes', 'test'): np.arange(8_000_000, 8_000_064)}
    families = set()
    for (dataset, split), ids in expected.items():
        with np.load(runs['datasets/'+dataset, '']/(split+'.npz')) as data:
            np.testing.assert_array_equal(data['ids'], ids)
        families.update(ids.tolist())
    for seed in COHORTS[cohort]:
        draws = set()
        for arm, steps in [('direct', 698), ('jepa', 687)]:
            root = runs[f'recipes/{arm}-s{seed}', '']
            fit = read(root/'fit.json')
            require(fit['config']['objective'] == arm and fit['config']['seed'] == seed and fit['steps'] == steps,
                    'Unexpected model or training work.')
            draws.add((fit['initial_sha256'], fit['prefix_sha256']))
            shutil.copyfile(root/'probe.safetensors', target/f'{cohort}-{seed}-{arm}.safetensors')
        require(len(draws) == 1, 'Unmatched training draws.')
    require(products(directory) == runs and inventory.read_bytes() == original, 'Export changed during capture.')
    (target/f'{cohort}-products.json').write_bytes(original)
    return families


def prepare(root, six, twelve):
    root.mkdir()
    code, project = root/'code', root/'project'
    frozen = code/'frozen'
    frozen.mkdir(parents=True)
    old = capture(six, 'six', frozen) | capture(twelve, 'twelve', frozen)
    hashes = {sha256(setup(i, w)[0].astype('f4').tobytes()).hexdigest() for i in old for w in (.5, 1.)}
    write(frozen/'panels.json', dict(seeds=COHORTS, previous=sorted(hashes)))
    for source in (SIMULATOR/'simulate.py', HERE/'jepa.py', HERE/'pattern_fields.py', HERE/'pattern_scores.py'):
        shutil.copyfile(source, code/source.name)
    v1.initialize(project, 'Does broad pattern or strength change the winner?', code_root='../code')
    (project/'notes').mkdir(exist_ok=True)
    shutil.copyfile(HERE.parents[1]/'docs/plans/single-computer-ai-research/w55-pattern-strength.md',
                    project/'notes/protocol.md')
    write(project/'environments/cpu.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python='3.12', packages=training_packages(False), device='cpu'))
    for name, title, inputs, argv, sources, outputs in [
        ('predict', 'Predict fresh families with the frozen models', {}, ['frozen'],
         ['frozen', 'jepa.py', 'simulate.py'], {'fields': 'forecasts.npz'}),
        ('exchange', 'Exchange pattern or strength and test a fitted scale',
         {'fields': {'from': 'steps/predict', 'output': 'fields'}}, ['{inputs.fields}'],
         [], {'errors': 'errors.npz', 'summary': 'summary.csv', 'fits': 'fits.csv'})]:
        script = 'pattern_fields.py' if name == 'predict' else 'pattern_scores.py'
        run = dict(environment='environments/cpu', command=['python', script, *argv, '{output}'],
                   sources=[script, *sources], env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                   resources=dict(cpu_threads=1, wall_hours=.1, disk_gb=.5),
                   outputs={key: dict(path=path, role='file') for key, path in outputs.items()})
        if inputs:
            run['inputs'] = inputs
        write(project/f'steps/{name}.json', dict(format='tuldok_definition_v1', kind='step', title=title, run=run))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'six', 'twelve'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    prepare(args.root, args.six, args.twelve)
