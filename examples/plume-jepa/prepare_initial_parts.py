"""Swap initial encoder and predictor weights independently at one fixed window stream."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import uuid

from prepare_readouts import record_design
from prepare_teacher import COHORTS, prepare as teacher, save

PARENTS = {True: '33ad948cb65421ee3937825e8c64063b1282e81a', False: 'c144b28cd8068d461940d47d2e3477b698016e3a'}


def design(quick):
    seeds = (307, 311) if quick else COHORTS['six']
    focal = 307 if quick else 97
    pairs = [(e, p) for e in seeds for p in seeds if e == p or focal in (e, p)]
    return focal, pairs


def prepare(root, quick=False, bundle=None):
    if root.exists():
        raise ValueError('Choose a new directory for the intervention.')
    focal, pairs = design(quick)
    project = root/'project'
    recipes = project/'recipes'
    if bundle:
        subprocess.run(['git', 'clone', '-q', '-b', 'seed-grid', bundle, root], check=True)
        parent = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
        if parent != PARENTS[quick]:
            raise ValueError('Use the matching seed-grid bundle or generate a fresh project.')
        subprocess.run(['git', 'switch', '-qc', 'initial-parts'], cwd=root, check=True)
        prototype = recipes/f'jepa-i{focal}-w{focal}.json'
        shutil.copy2(Path(__file__).with_name('jepa.py'), root/'code/jepa.py')
    else:
        teacher(root, 'six', quick)
        prototype = recipes/f'jepa-s{focal}.json'
        subprocess.run(['git', 'init', '-q', '-b', 'initial-parts', root], check=True)

    study = json.loads((project/'tuldok.json').read_bytes())
    title = 'JEPA encoder and predictor pilot' if quick else 'JEPA seed 97 · encoder and predictor'
    save(project/'tuldok.json', dict(study, name=title, id=uuid.uuid4().hex))
    template = json.loads(prototype.read_bytes())
    for path in recipes.glob('*.json'):
        path.unlink()
    subjects = []
    for encoder, predictor in pairs:
        for arm in ('jepa', 'center'):
            name = f'{arm}-e{encoder}-p{predictor}'
            template['run']['settings'].update(seed=focal, stream=focal, order='original', objective=arm,
                                               encoder_seed=encoder, predictor_seed=predictor)
            save(recipes/(name+'.json'), dict(template, title=name))
            subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/probe.safetensors'))
    controls = dict(encoder_seed=focal, predictor_seed=focal, objective='jepa')
    record_design(project, controls, '{objective:.1} e{encoder_seed} p{predictor_seed}')
    path = project/'benchmarks/test.json'
    save(path, dict(json.loads(path.read_bytes()), subjects=subjects))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--bundle', type=Path, help='Trusted archived W63 Git bundle for this profile')
    prepare(**vars(parser.parse_args()))
