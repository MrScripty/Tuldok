"""Create a Tuldok study from the W19 frozen fits and W70 subset counts."""
import argparse
from pathlib import Path
import shutil

from prepare_readouts import HERE, SEEDS, SIMULATOR, training_packages, v1, write
from verify import products, read, require


def prepare(root, replication, subsets):
    root.mkdir()
    project, code = root/'project', root/'code'
    inputs = code/'inputs'
    inputs.mkdir(parents=True)
    for name, directory in [('replication', replication), ('subsets', subsets)]:
        inventory = directory/'products.json'
        raw = inventory.read_bytes()
        runs = products(directory)
        if name == 'replication':
            shutil.copyfile(runs['datasets/plumes', '']/'test.npz', inputs/'test.npz')
            for seed in SEEDS:
                pair = set()
                for arm, steps in [('direct', 698), ('jepa', 687)]:
                    subject = f'{arm}-s{seed}'
                    recipe = runs['recipes/'+subject, '']
                    fit = read(recipe/'fit.json')
                    cfg = fit['config']
                    require((cfg['seed'], cfg['objective'], fit['steps']) == (seed, arm, steps), 'Wrong fit')
                    pair.add((fit['initial_sha256'], fit['prefix_sha256']))
                    shutil.copyfile(recipe/'probe.safetensors', inputs/(subject+'.safetensors'))
                require(len(pair) == 1, 'Unmatched fit pair')
        else:
            shutil.copyfile(runs['steps/subsets', '']/'families.csv', inputs/'families.csv')
        require(products(directory) == runs and inventory.read_bytes() == raw, 'Source inventory changed')
        (inputs/(name+'-products.json')).write_bytes(raw)
    scripts = [HERE/'orientation.py', HERE/'jepa.py', SIMULATOR/'simulate.py']
    for p in scripts:
        shutil.copyfile(p, code/p.name)
    v1.initialize(project, 'JEPA · Does rotating the plume change the winner?', code_root='../code')
    write(project/'environments/python.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python='3.12', packages=training_packages(False), device='cpu'))
    run = dict(command=['python', 'orientation.py', 'inputs', '{output}'], environment='environments/python',
               sources=[p.name for p in scripts]+['inputs'],
               env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
               resources=dict(cpu_threads=1, wall_hours=0.1, disk_gb=0.1),
               outputs=dict(scores=dict(path='orientations.csv', role='data'), errors=dict(path='errors.npz', role='data')))
    write(project/'steps/orientation.json', dict(format='tuldok_definition_v1', kind='step',
          title='Transform the same 64 plumes and both commands eight ways', run=run))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'replication', 'subsets'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    prepare(args.root, args.replication, args.subsets)
