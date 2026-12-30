"""Cross the W60 teacher's weight seeds and ordered window streams without editing the trainer."""
import argparse
import json
from pathlib import Path
import subprocess
import uuid

from prepare_readouts import record_design
from prepare_teacher import COHORTS, save

PARENTS = {'5ad664fb7eed8194bdc58184cfb649c7de5ccfcf': (307, 311),
           'd61d7947758157e0aaf7c2e3f8afebfb8fa8f540': COHORTS['six']}


def prepare(bundle, root):
    if root.exists():
        raise ValueError('Choose a new directory outside the source study.')
    subprocess.run(['git', 'clone', '-q', '-b', 'teacher', bundle, root], check=True)
    parent = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    if parent not in PARENTS:
        raise ValueError('Expected a trusted W60 pilot or six-pair Git bundle.')
    subprocess.run(['git', 'switch', '-qc', 'seed-grid'], cwd=root, check=True)
    seeds = PARENTS[parent]
    project = root / 'project'
    manifest = project / 'tuldok.json'
    doc = json.loads(manifest.read_bytes())
    name = 'JEPA seed 97 · weights and windows' if 97 in seeds else 'JEPA weights and windows pilot'
    save(manifest, dict(doc, id=uuid.uuid4().hex, name=name))
    recipes = project / 'recipes'
    prototype = json.loads((recipes / f'jepa-s{seeds[0]}.json').read_bytes())
    for path in recipes.glob('*.json'):
        path.unlink()
    subjects = []
    for init in seeds:
        for stream in seeds:
            for arm in ('jepa', 'center'):
                key = f'{arm}-i{init}-w{stream}'
                prototype['run']['settings'].update(seed=init, stream=stream, order='original', objective=arm)
                save(recipes / (key + '.json'), dict(prototype, title=key))
                subjects.append(dict(name=key, recipe='recipes/' + key, argument='{recipe}/probe.safetensors'))
    record_design(project, lambda seed: dict(stream=seed, objective='jepa'), '{objective} w{stream}')
    path = project / 'benchmarks/test.json'
    save(path, dict(json.loads(path.read_bytes()), subjects=subjects))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('root', type=Path)
    prepare(**vars(parser.parse_args()))
