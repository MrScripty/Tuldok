"""Create a Tuldok study from the W19 frozen fits and W71 untransformed scores."""
import argparse
from pathlib import Path
import shutil

from prepare_readouts import HERE, SEEDS, SIMULATOR, training_packages, v1, write
from verify import products, read, require


def prepare(root, replication, orientation):
    root.mkdir()
    project, code = root/'project', root/'code'
    inputs = code/'inputs'
    inputs.mkdir(parents=True)
    for name, directory in [('replication', replication), ('orientation', orientation)]:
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
            shutil.copyfile(runs['steps/orientation', '']/'errors.npz', inputs/'original.npz')
        require(products(directory) == runs and inventory.read_bytes() == raw, 'Source inventory changed')
        (inputs/(name+'-products.json')).write_bytes(raw)
    scripts = [HERE/'width_curve.py', HERE/'jepa.py', HERE/'material_response.py',
               HERE/'spatial_bands.py', SIMULATOR/'simulate.py']
    for p in scripts:
        shutil.copyfile(p, code/p.name)
    v1.initialize(project, 'JEPA · Does width or mass change the winner?', code_root='../code')
    write(project/'environments/python.json', dict(format='tuldok_definition_v1', kind='environment',
          title='CPU PyTorch', python='3.12', packages=training_packages(False), device='cpu'))
    run = dict(command=['python', 'width_curve.py', 'inputs', '{output}'], environment='environments/python',
               sources=[p.name for p in scripts]+['inputs'],
               env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
               resources=dict(cpu_threads=1, wall_hours=0.1, disk_gb=0.1),
               outputs=dict(scores=dict(path='curve.csv', role='data'), errors=dict(path='errors.npz', role='data')))
    write(project/'steps/curve.json', dict(format='tuldok_definition_v1', kind='step',
          title='Compare seven widths and two matched mass controls', run=run))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'replication', 'orientation'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    prepare(args.root, args.replication, args.orientation)
