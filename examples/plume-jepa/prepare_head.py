"""Build W49 from the replication definitions with only the direct training recipes."""
import argparse
from itertools import product
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, record_design, templates, write


def cells(quick):
    return product((307, 311) if quick else (227, 233), repeat=3)


def generate(root, quick):
    templates(root, quick)
    project, code = root/'project', root/'code'
    shutil.copy2(HERE/'fit_head.py', code)
    manifest = project/'tuldok.json'
    study = json.loads(manifest.read_bytes())
    study['name'] = 'Does the initial training head explain the shift against JEPA?'
    manifest.write_text(json.dumps(study, indent=2)+'\n')
    bench = project/'benchmarks/test.json'
    doc = json.loads(bench.read_bytes())
    recipes = project/'recipes'
    template = next(recipes.glob('direct-s*.json'))
    recipe = json.loads(template.read_bytes())
    for subject in doc['subjects']:
        (project/(subject['recipe']+'.json')).unlink()
    doc['subjects'] = []
    run = recipe['run']
    run['command'][1] = 'fit_head.py'
    run['sources'].append('fit_head.py')
    run['outputs']['trace'] = dict(path='snapshots.safetensors', role='weights')
    del run['settings']['paired_steps']
    for seed, head, stream in cells(quick):
        name = recipe['title'] = f'direct-b{seed}-h{head}-w{stream}'
        run['settings'].update(seed=seed, head=head, stream=stream)
        write(recipes/(name+'.json'), recipe)
        doc['subjects'].append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/probe.safetensors'))
    bench.write_text(json.dumps(doc, indent=2)+'\n')
    record_design(project, lambda seed: dict(stream=seed, head=seed), 's{stream} h{head}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    generate(args.destination, args.quick)
