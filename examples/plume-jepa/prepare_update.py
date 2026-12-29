"""Cross the three parts of a direct training state after one optimizer update."""
import argparse
from itertools import product
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, record_design, templates, write


def generate(root, quick):
    templates(root, quick)
    project = root/'project'
    shutil.copy2(HERE/'first_update.py', root/'code')
    manifest = project/'tuldok.json'
    study = json.loads(manifest.read_bytes())
    study['name'] = 'Which part of the first update changes the direct comparison with JEPA?'
    manifest.write_text(json.dumps(study, indent=2)+'\n')
    path = project/'benchmarks/test.json'
    bench = json.loads(path.read_bytes())
    recipes = project/'recipes'
    recipe = json.loads(next(recipes.glob('direct-s*.json')).read_bytes())
    for subject in bench['subjects']:
        (project/(subject['recipe']+'.json')).unlink()
    bench['subjects'] = []
    run = recipe['run']
    run['command'][1] = 'first_update.py'
    run['sources'].append('first_update.py')
    run['outputs']['states'] = dict(path='states.safetensors', role='weights')
    del run['settings']['paired_steps']
    seeds = [307, 311] if quick else [227, 233]
    for seed, stream, weights, moments, head in product(seeds, repeat=5):
        name = recipe['title'] = f'b{seed}-s{stream}-w{weights}-m{moments}-h{head}'
        run['settings'].update(seed=seed, stream=stream, weights=weights, moments=moments, head=head, donors=seeds)
        write(recipes/(name+'.json'), recipe)
        bench['subjects'].append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/probe.safetensors'))
    path.write_text(json.dumps(bench, indent=2)+'\n')
    record_design(project, lambda seed: dict(stream=seed, weights=seed, moments=seed, head=seed),
                  's{stream}w{weights}m{moments}h{head}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    generate(args.destination, args.quick)
