"""Prepare the eight-cell training study from the standard paired readout design."""
import argparse
from itertools import product
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, record_design, templates, write


def generate(root, quick):
    templates(root, quick)
    project = root/'project'
    for name in ('material_data.py', 'fit_material.py'):
        shutil.copy2(HERE/name, root/'code'/name)
    data = project/'datasets/plumes.json'
    dataset = json.loads(data.read_bytes())
    run = dataset['run']
    run['command'][1] = 'material_data.py'
    run['sources'].append('material_data.py')
    run['outputs']['train']['path'] = 'train'
    run['resources']['disk_gb'] = 0.35  # Four training panels plus calibration and test arrays.
    dataset['title'] = 'Paired initial geometries and material amounts'
    data.write_text(json.dumps(dataset, indent=2)+'\n')

    benchmark = project/'benchmarks/test.json'
    test = json.loads(benchmark.read_bytes())
    originals, test['subjects'] = test['subjects'], []
    for subject in originals:
        recipe = project/(subject['recipe']+'.json')
        template = json.loads(recipe.read_bytes())
        recipe.unlink()
        run = template['run']
        run['command'][1] = 'fit_material.py'
        run['sources'].append('fit_material.py')
        run['outputs']['actual'] = dict(path='actual.json', role='report')
        settings = run['settings']
        del settings['steps']
        settings['updates'] = dict(direct=8, jepa=8) if quick else dict(direct=698, jepa=687)
        for geometry, amount in product(('wide', 'narrow'), repeat=2):
            name = f"{geometry}-{amount}-{subject['name']}"
            ref = 'recipes/'+name
            template['title'] = name
            settings.update(geometry=geometry, amount=amount)
            write(project/(ref+'.json'), template)
            test['subjects'].append(dict(subject, name=name, recipe=ref))
    test['title'] = 'Recover front strength after varying training geometry and amount'
    benchmark.write_text(json.dumps(test, indent=2)+'\n')
    record_design(project, lambda seed: dict(geometry='wide', amount='wide', objective='direct'),
                  '{objective:.1} {geometry} {amount}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    generate(args.destination, args.quick)
