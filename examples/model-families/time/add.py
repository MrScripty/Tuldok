"""Add the clock intervention to a private model-family project."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys


def write(path, obj):
    with path.open('x') as stream:
        print(json.dumps(obj, indent=2), file=stream)


def add(root):
    code, project = root/'code', root/'project'
    digest = hashlib.sha256((code/'control.py').read_bytes()).hexdigest()
    recipes = project/'recipes'
    template = json.loads((recipes/'control-s17.json').read_bytes())
    spec = json.loads((project/'benchmarks/control.json').read_bytes())
    spec.update(title='Does observing time improve steering?', subjects=[], cases=dict(count=512, split='test'),
                metrics=[dict(id=k, title=t, better='lower') for k, t in [
                    ('late', 'Last ten decisions'), ('total', 'Whole episode'), ('masked', 'Late with zero input')]])
    spec['run'].update(command=['python', 'clock_eval.py', '{subject}', '{subject.name}', '{benchmark.name}', '{output}'],
                       sources=['clock_eval.py', 'common.py', 'clock_policy.py', 'control.py'])
    for name in ('clock_policy.py', 'clock_eval.py'):
        with (code/name).open('xb') as target:
            target.write(Path(__file__).with_name(name).read_bytes())
    for seed in range(101, 117):
        for signal in ('constant', 'clock'):
            name = f'{signal}-s{seed}'
            recipe = deepcopy(template)
            recipe.update(title=f'Steering with {signal} input · seed {seed}', labels=dict(short=f'{signal} {seed}'))
            run = recipe['run']
            run['sources'].append('clock_policy.py')
            run['settings'].update(module='clock_policy', seed=seed, signal=signal, control_sha256=digest)
            write(recipes/f'{name}.json', recipe)
            spec['subjects'].append(dict(name=name, recipe=f'recipes/{name}', argument='{recipe}/model.safetensors'))
    write(project/'benchmarks/clock.json', spec)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
