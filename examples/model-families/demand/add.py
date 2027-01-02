"""Add two separate validation stages to a recovered Steering cross project."""
import json
from pathlib import Path
import sys


def save(path, record):
    with path.open('x') as out:
        print(json.dumps(record, indent=2), file=out)


def add(root):
    recipes = root/'project/recipes'
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'priority.json').read_bytes())
    spec['subjects'] = []
    recipe = json.loads((recipes/'timing-clock-301.json').read_bytes())
    for seed in range(401, 425):
        name = f'timing-clock-{seed}'
        recipe['title'] = f'Clock training · seed {seed}'
        recipe['labels']['short'] = f'clock {seed}'
        recipe['run']['settings']['seed'] = seed
        save(recipes/f'{name}.json', recipe)
        spec['subjects'].append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/model.safetensors'))
    with (root/'code/demand_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('demand_eval.py').read_bytes())
    spec['run']['sources'].remove('choices.json')
    spec['run']['sources'].append('demand_eval.py')
    spec['run']['command'][1] = 'demand_eval.py'
    spec['cases']['count'] = 2048
    spec['title'] = 'Does forecast priority transfer to fresh controllers?'
    save(benchmarks/'transfer.json', spec)
    spec['title'] = 'How often would priority change a reverse request?'
    spec['metrics'] = [dict(id='replaced', title='New request selected', better='higher')]
    save(benchmarks/'demand.json', spec)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
