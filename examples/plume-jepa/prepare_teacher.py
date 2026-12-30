"""Train the original controls and two teacher projections on either historical panel."""
import argparse
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, SEEDS, record_design, templates

COHORTS = {'six': (71, 83, 97, 109, 127, 139), 'twelve': SEEDS}
UPDATES = dict(direct=698, jepa=687, radial=687, center=687)
MEASURES = dict(raw='Learned magnitude', components='Magnitude from signed components',
                density='Magnitude from density', field='Density field')


def save(path, doc):
    path.write_text(json.dumps(doc, indent=2)+'\n')


def prepare(root, cohort, quick):
    seeds = (307, 311) if quick else COHORTS[cohort]
    schedule = {key: 8 for key in UPDATES} if quick else UPDATES
    templates(root, quick)
    project = root/'project'
    manifest = project/'tuldok.json'
    study = json.loads(manifest.read_bytes())
    study['name'] = f"JEPA teacher neighborhood ({cohort} pairs)" if not quick else 'JEPA teacher pilot'
    save(manifest, study)
    if cohort == 'six' and not quick:
        dataset = project/'datasets/plumes.json'
        data = json.loads(dataset.read_bytes())
        data['run']['command'].append('original')
        save(dataset, data)

    recipes = project/'recipes'
    prototype = json.loads(next(recipes.glob('jepa-*.json')).read_bytes())
    for path in recipes.glob('*.json'):
        path.unlink()
    settings = prototype['run']['settings']
    del settings['steps']
    subjects = []
    for seed in seeds:
        for objective in schedule:
            name = f'{objective}-s{seed}'
            settings.update(seed=seed, objective=objective, updates=schedule)
            save(recipes/(name+'.json'), dict(prototype, title=name))
            subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/probe.safetensors'))
    record_design(project, lambda seed: dict(objective='jepa'), '{objective}')

    shutil.copy2(HERE/'component_probe.py', root/'code')
    (root/'code/score_readouts.py').unlink()
    path = project/'benchmarks/test.json'
    test = json.loads(path.read_bytes())
    metrics = [dict(id=domain+'_'+key, title=f'{domain.title()} {label} relative error', better='lower')
               for domain in ('ordinary', 'sharp') for key, label in MEASURES.items()]
    test.update(title='Density and edge errors', subjects=subjects, metrics=metrics, summary=dict(group_by=['future']))
    run = test['run']
    run['inputs']['calibration'] = {'from': 'datasets/plumes', 'output': 'validation'}
    run['sources'][0] = 'component_probe.py'
    run['command'] = ['python', 'component_probe.py', 'teacher', '{inputs.data}', '{inputs.calibration}',
                      '{subject}', '{subject.name}', '{benchmark.name}', '{output}']
    save(path, test)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('cohort', choices=COHORTS)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    prepare(args.destination, args.cohort, args.quick)
