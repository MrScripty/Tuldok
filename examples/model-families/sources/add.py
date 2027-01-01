"""Add a fully crossed steering experiment to a private model-family pilot."""
from copy import deepcopy
import hashlib
from itertools import product
import json
from pathlib import Path
import sys

LEVELS = (101, 106, 111, 116)


def write(path, doc):
    with path.open('x') as f:
        print(json.dumps(doc, indent=2), file=f)


def add(root):
    project, code = root/'project', root/'code'
    digest = hashlib.sha256((code/'control.py').read_bytes()).hexdigest()
    template = json.loads((project/'recipes/control-s17.json').read_bytes())
    spec = json.loads((project/'benchmarks/control.json').read_bytes())
    for file in ('sources.py', 'source_eval.py'):
        with (code/file).open('xb') as f:
            f.write(Path(__file__).with_name(file).read_bytes())
    spec.update(title='Sources of steering variation', subjects=[], cases=dict(count=512, split='test'),
                metrics=[dict(id='late', title='Last ten decisions', better='lower'),
                         dict(id='total', title='Whole episode', better='lower')])
    spec['run'].update(command=['python', 'source_eval.py', '{subject}', '{subject.name}', '{benchmark.name}', '{output}'],
                       sources=['source_eval.py', 'common.py', 'sources.py', 'control.py'])
    for init, starts, seed, signal in product(LEVELS, LEVELS, LEVELS, ('constant', 'clock')):
        name = f'grid-{signal}-{init}-{starts}-{seed}'
        recipe = deepcopy(template)
        recipe.update(title=f'{signal.title()} · weights {init}, starts {starts}, actions {seed}',
                      labels=dict(short=f'{signal} {init}/{starts}/{seed}'))
        run = recipe['run']
        run['sources'].append('sources.py')
        run['settings'].update(module='sources', seed=seed, signal=signal, init=init, starts=starts,
                               control_sha256=digest)
        write(project/f'recipes/{name}.json', recipe)
        spec['subjects'].append(dict(name=name, recipe=f'recipes/{name}', argument='{recipe}/model.safetensors'))
    write(project/'benchmarks/sources.json', spec)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
