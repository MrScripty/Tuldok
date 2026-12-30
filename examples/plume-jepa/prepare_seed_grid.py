"""Cross the W60 teacher's weight seeds and ordered window streams without editing the trainer."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import uuid

from prepare_readouts import record_design
from prepare_teacher import COHORTS, prepare as prepare_teacher, save

PILOT = (307, 311)
PARENTS = {'5ad664fb7eed8194bdc58184cfb649c7de5ccfcf': PILOT,
           'd61d7947758157e0aaf7c2e3f8afebfb8fa8f540': COHORTS['six']}


GRID_REVISIONS = {True: '33ad948cb65421ee3937825e8c64063b1282e81a', False: 'c144b28cd8068d461940d47d2e3477b698016e3a'}


def generated_seeds(root, profile):
    """Accept a local reproduction only when the generated study matches except for its ID."""
    with TemporaryDirectory() as tmp:
        expected = Path(tmp)/'workspace'
        prepare_teacher(expected, 'six', profile == 'quick')

        def inputs(folder):
            files = {}
            for part in ('project', 'code'):
                for path in (folder/part).rglob('*'):
                    if path.is_file():
                        files[path.relative_to(folder)] = path.read_bytes()
            doc = json.loads(files.pop(Path('project/tuldok.json')))
            del doc['id']
            return doc, files

        if inputs(root) != inputs(expected):
            raise ValueError('Expected the unmodified generated teacher project.')
    return PILOT if profile == 'quick' else COHORTS['six']


def prepare(bundle, root, generated=None):
    if root.exists():
        raise ValueError('Choose a new directory outside the source study.')
    subprocess.run(['git', 'clone', '-q', '-b', 'teacher', bundle, root], check=True)
    parent = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    if generated:
        seeds = generated_seeds(root, generated)
    elif parent in PARENTS:
        seeds = PARENTS[parent]
    else:
        raise ValueError('Expected a trusted W60 pilot or six-pair Git bundle.')
    subprocess.run(['git', 'switch', '-qc', 'seed-grid'], cwd=root, check=True)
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


def intervention(root, quick, bundle, *, branch, title, variants, controls, label):
    """Create a new W63 follow-up with the same windows, benchmark and design links."""
    if root.exists():
        raise ValueError('Choose a new directory for the intervention.')
    focal = PILOT[0] if quick else 97
    project = root/'project'
    recipes = project/'recipes'
    if bundle:
        subprocess.run(['git', 'clone', '-q', '-b', 'seed-grid', bundle, root], check=True)
        parent = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
        if parent != GRID_REVISIONS[quick]:
            raise ValueError('Use the matching seed-grid bundle or generate a fresh project.')
        subprocess.run(['git', 'switch', '-qc', branch], cwd=root, check=True)
        prototype = recipes/f'jepa-i{focal}-w{focal}.json'
        shutil.copy2(Path(__file__).with_name('jepa.py'), root/'code/jepa.py')
    else:
        prepare_teacher(root, 'six', quick)
        prototype = recipes/f'jepa-s{focal}.json'
        subprocess.run(['git', 'init', '-q', '-b', branch, root], check=True)

    study = json.loads((project/'tuldok.json').read_bytes())
    save(project/'tuldok.json', dict(study, name=title, id=uuid.uuid4().hex))
    template = json.loads(prototype.read_bytes())
    for path in recipes.glob('*.json'):
        path.unlink()
    subjects = []
    for name, settings in variants:
        template['run']['settings'].update(stream=focal, order='original', **settings)
        save(recipes/(name+'.json'), dict(template, title=name))
        subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/probe.safetensors'))
    record_design(project, controls, label)
    path = project/'benchmarks/test.json'
    save(path, dict(json.loads(path.read_bytes()), subjects=subjects))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('root', type=Path)
    parser.add_argument('--generated', choices=('quick', 'six'),
                        help='Use a locally generated teacher bundle in place of the archived revision.')
    prepare(**vars(parser.parse_args()))
