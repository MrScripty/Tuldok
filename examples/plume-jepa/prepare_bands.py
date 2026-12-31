"""Create a private, CPU-only Tuldok analysis from the W17 and W19 product exports."""
import argparse
from hashlib import sha256
from importlib import metadata
from pathlib import Path
import shutil
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from case_overlap import PANELS
from verify import JEPA, products, read, require
from verify_readouts import close, gradient, panel
from prepare import write
from tuldok_project import v1


@torch.no_grad()
def fields(cohort, select):
    start, seeds, _ = PANELS[cohort]
    data = select(cohort, 'datasets/panel' if cohort == 'six' else 'datasets/plumes')
    ids = np.arange(start, start+64)
    calibration = np.arange(start-1_000_000, start-1_000_000+32)
    cases = {width: panel(data, 'test', ids, width) for width in ('sharp', 'ordinary')}
    arrays = dict(ids=ids, seeds=seeds, **{width: batch[2] for width, batch in cases.items()})
    for seed in seeds:
        draws = set()
        for arm, steps in [('direct', 698), ('jepa', 687)]:
            name = f'{arm}-s{seed}'
            recipe = select(cohort, 'recipes/'+name)
            record = read(recipe/'fit.json')
            cfg = record['config']
            require(cfg['seed'] == seed and cfg['objective'] == arm and record['steps'] == steps,
                    f'Unexpected fit for {name}.')
            draws.add((record['initial_sha256'], record['prefix_sha256']))
            state = load_file(recipe/'probe.safetensors')
            np.testing.assert_array_equal(state['calibration'].numpy(), calibration)
            model = JEPA(16).eval()
            model.load_state_dict({key: state[key] for key in model.state_dict()})
            with np.load(select(cohort, 'benchmarks/test', name)/'fields.npz') as saved:
                np.testing.assert_array_equal(saved['ids'], ids)
                for width, (frame, command, target) in cases.items():
                    close(gradient(target), saved[width+'_truth'])
                    features = model(frame, command, True).movedim(1, -1).double()
                    for route in ('density', 'magnitude'):
                        field = (features @ state[route] + state[route+'_bias']).numpy()
                        close(gradient(field) if route == 'density' else field, saved[width+'_'+route])
                        arrays[f'{width}/{seed}/{route}/{arm}'] = field
        require(len(draws) == 1, f'Unmatched initial state or sampling prefix at {seed}.')
    return arrays


def extract(directory, cohort, destination):
    inventory = directory/'products.json'
    digest = sha256(inventory.read_bytes()).hexdigest()
    runs = products(directory)
    arrays = fields(cohort, lambda _, ref, subject='': runs[ref, subject])
    # Preserve the exact recipe and evaluation run IDs alongside the fields.
    require(products(directory) == runs and sha256(inventory.read_bytes()).hexdigest() == digest,
            'Export changed during extraction.')
    shutil.copyfile(inventory, destination/(cohort+'-products.json'))
    np.savez_compressed(destination/(cohort+'.npz'), **arrays)


def prepare(root, six, twelve):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    root.mkdir()
    project, code = root/'project', root/'code'
    inputs = code/'inputs'
    inputs.mkdir(parents=True)
    extract(six, 'six', inputs)
    extract(twelve, 'twelve', inputs)
    script = 'spatial_bands.py'
    shutil.copyfile(Path(__file__).with_name(script), code/script)
    v1.initialize(project, 'Which spatial scales carry the JEPA reversal?', code_root='../code')
    write(project/'environments/python.json', dict(
        format='tuldok_definition_v1', kind='environment', title='CPU NumPy', device='cpu',
        packages={'numpy': metadata.version('numpy')}, python=f'{sys.version_info.major}.{sys.version_info.minor}'))
    run = dict(command=['python', script, 'inputs', '{output}'], environment='environments/python',
               sources=[script, 'inputs'], env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
               resources=dict(cpu_threads=1, wall_hours=0.05, disk_gb=0.1),
               outputs=dict(report=dict(path='report.json', role='report'), errors=dict(path='errors.npz', role='data')))
    write(project/'steps/bands.json', dict(format='tuldok_definition_v1', kind='step',
                                           title='Swap spatial bands in paired predictions', run=run))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'six', 'twelve'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    prepare(args.root, args.six, args.twelve)
