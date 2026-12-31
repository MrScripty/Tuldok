"""Create a Tuldok study from the W19 frozen fits and W72 mass controls."""
import argparse
from pathlib import Path
import shutil

from prepare_readouts import HERE, SEEDS, SIMULATOR, training_packages, v1, write
from verify import products, read, require


def prepare(root, replication, curve):
    root.mkdir()
    project, code = root/'project', root/'code'
    inputs = code/'inputs'
    inputs.mkdir(parents=True)
    for name, directory in [('replication', replication), ('curve', curve)]:
        inventory = directory/'products.json'
        raw = inventory.read_bytes()
        runs = products(directory)
        if name == 'replication':
            shutil.copyfile(runs['datasets/plumes', '']/'scenes.json', inputs/'scenes.json')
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
            row, = read(inventory)['products']
            require(row['content_sha256'] == '40d8055ae67e2b5de32002d6271eb0b33f321911450e0051a85ccb76d42f4cc4',
                    'Expected the corrected W72 outputs.')
            shutil.copyfile(runs['steps/curve', '']/'errors.npz', inputs/'curve.npz')
        require(products(directory) == runs and inventory.read_bytes() == raw, 'Source inventory changed')
        (inputs/(name+'-products.json')).write_bytes(raw)
    scripts = [HERE/'empty_response.py', HERE/'jepa.py', HERE/'material_response.py',
               HERE/'spatial_bands.py', SIMULATOR/'simulate.py']
    for p in scripts:
        shutil.copyfile(p, code/p.name)
    v1.initialize(project, 'JEPA · What does an empty plume predict?', code_root='../code')
    write(project/'environments/python.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python='3.12', packages=training_packages(False), device='cpu'))
    run = dict(command=['python', 'empty_response.py', 'inputs', '{output}'], environment='environments/python',
               sources=[p.name for p in scripts]+['inputs'],
               env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
               resources=dict(cpu_threads=1, wall_hours=0.1, disk_gb=0.1),
               outputs=dict(scores=dict(path='summary.csv', role='data'), errors=dict(path='errors.npz', role='data')))
    write(project/'steps/response.json', dict(format='tuldok_definition_v1', kind='step',
          title='Separate empty predictions from nonlinear responses to mass', run=run))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'replication', 'curve'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    prepare(args.root, args.replication, args.curve)
