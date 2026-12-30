"""Cross the starting EMA teacher with intact students on one shared window sequence."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import uuid

from prepare_readouts import record_design
from prepare_seed_grid import PILOT
from prepare_teacher import COHORTS, prepare as teacher, save


PARENTS = {True: '33ad948cb65421ee3937825e8c64063b1282e81a', False: 'c144b28cd8068d461940d47d2e3477b698016e3a'}


def prepare(root, quick=False, bundle=None):
    if root.exists():
        raise ValueError('Choose a new directory outside the source study.')
    stream = 307 if quick else 97
    seeds = PILOT if quick else COHORTS['six']
    project = root/'project'
    recipes = project/'recipes'
    if bundle:
        subprocess.run(['git', 'clone', '-q', '-b', 'seed-grid', bundle, root], check=True)
        if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip() != PARENTS[quick]:
            raise ValueError('Use the matching seed-grid bundle or generate a fresh project.')
        subprocess.run(['git', 'switch', '-qc', 'teacher-start'], cwd=root, check=True)
        shutil.copy2(Path(__file__).with_name('jepa.py'), root/'code/jepa.py')
        source = recipes/f'jepa-i{stream}-w{stream}.json'
    else:
        teacher(root, 'six', quick)
        source = recipes/f'jepa-s{stream}.json'
        subprocess.run(['git', 'init', '-q', '-b', 'teacher-start', root], check=True)

    title = 'JEPA teacher start pilot' if quick else 'JEPA seed 97 · starting teacher and student'
    manifest = project/'tuldok.json'
    save(manifest, dict(json.loads(manifest.read_bytes()), name=title, id=uuid.uuid4().hex))
    template = json.loads(source.read_bytes())
    for path in recipes.glob('*.json'):
        path.unlink()
    subjects = []
    for student in seeds:
        for target in seeds:
            for arm in ('jepa', 'center'):
                name = f'{arm}-s{student}-t{target}'
                template['run']['settings'].update(seed=student, teacher_seed=target, stream=stream,
                                                   order='original', objective=arm)
                save(recipes/(name+'.json'), dict(template, title=name))
                subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/probe.safetensors'))
    record_design(project, lambda seed: dict(teacher_seed=seed, objective='jepa'), '{objective} t{teacher_seed}')
    path = project/'benchmarks/test.json'
    save(path, dict(json.loads(path.read_bytes()), subjects=subjects))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--bundle', type=Path, help='Trusted W63 seed-grid bundle with the same profile')
    prepare(**vars(parser.parse_args()))
