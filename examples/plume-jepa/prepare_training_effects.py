"""Prepare a local W62 analysis from the W61 Git bundle and trusted full product exports."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import uuid

import numpy as np

from spatial_access import COHORTS
from training_effects import ARMS
from verify import products, read, require

HERE = Path(__file__).resolve().parent


def same_arrays(a, b):
    with np.load(a) as left, np.load(b) as right:
        require(set(left.files) == set(right.files), 'Changed array inventory.')
        for key in left:
            np.testing.assert_array_equal(left[key], right[key])


def save(path, data):
    path.write_text(json.dumps(data, indent=2)+'\n')


def prepare(root, bundle, original, six, twelve):
    if root.exists():
        raise ValueError('Choose a fresh analysis directory.')
    subprocess.run(['git', 'clone', '-q', '-b', 'exchange', '--', bundle.resolve(), root], check=True)
    subprocess.run(['git', '-C', root, 'switch', '-qc', 'training-effects'], check=True)
    project, code = root/'project', root/'code'
    manifest = project/'tuldok.json'
    doc = read(manifest)
    frozen = code/'frozen'
    prior = code/'original'
    prior.mkdir()
    for source, label in [(original, 'prior'), (six, 'six'), (twelve, 'twelve')]:
        inventory = (source/'products.json').read_bytes()
        runs = products(source)
        if label == 'prior':
            require(json.loads(inventory)['project_id'] == doc['id'], 'Wrong panel exchange project.')
            shutil.copyfile(runs['steps/cross', '']/'errors.npz', prior/'errors.npz')
            (prior/'products.json').write_bytes(inventory)
        else:
            data = runs['datasets/plumes', '']
            for split in ('validation', 'test'):
                same_arrays(data/(split+'.npz'), frozen/f'{label}-{split}.npz')
            for seed in COHORTS[label]:
                for arm in ARMS:
                    name = f'{arm}-s{seed}'
                    shutil.copyfile(runs['recipes/'+name, '']/'probe.safetensors', frozen/(name+'.safetensors'))
            (frozen/f'{label}-products.json').write_bytes(inventory)
        require(products(source) == runs and (source/'products.json').read_bytes() == inventory, 'Source changed.')
    save(manifest, dict(doc, id=uuid.uuid4().hex, name='JEPA · Training scenes or seeds?'))
    shutil.copyfile(HERE/'training_effects.py', code/'training_effects.py')
    template = read(project/'steps/effects.json')
    template['title'] = 'Separate training scenes from paired seeds'
    template['run'].update(sources=['training_effects.py', 'original'],
                           command=['python', 'training_effects.py', 'original/errors.npz',
                                    '{inputs.errors}', '{output}'])
    save(project/'steps/training.json', template)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'bundle', 'original', 'six', 'twelve'):
        parser.add_argument(key, type=Path)
    prepare(**vars(parser.parse_args()))
