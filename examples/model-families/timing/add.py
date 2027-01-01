"""Extend a private model-family pilot with matched training interventions."""
import hashlib
from itertools import product
import json
from pathlib import Path
import sys


def write(path, doc):
    with path.open('x') as f:
        print(json.dumps(doc, indent=2), file=f)


def add(root):
    project, code = root/'project', root/'code'
    digest = hashlib.sha256((code/'control.py').read_bytes()).hexdigest()
    template = (project/'recipes/control-s17.json').read_bytes()
    spec = json.loads((project/'benchmarks/control.json').read_bytes())
    for file in ('timing.py', 'timing_eval.py'):
        with (code/file).open('xb') as f:
            f.write(Path(__file__).with_name(file).read_bytes())
    metrics = dict(zero='No clock', fixed='Same fixed reading', moving='Correct time', total='Full cost without time')
    spec.update(title='Timing during steering training', subjects=[], cases=dict(count=512, split='test'),
                metrics=[dict(id=k, title=v, better='lower') for k, v in metrics.items()])
    spec['run'].update(command=['python', 'timing_eval.py', '{subject}', '{subject.name}', '{benchmark.name}', '{output}'],
                       sources=['timing_eval.py', 'common.py', 'timing.py', 'control.py'])
    for seed, signal in product(range(201, 233), ('constant', 'clock', 'shuffle')):
        name = f'timing-{signal}-{seed}'
        recipe = json.loads(template)
        recipe.update(title=f'{signal.title()} training · seed {seed}', labels=dict(short=f'{signal} {seed}'))
        recipe['run']['sources'].append('timing.py')
        recipe['run']['settings'].update(module='timing', seed=seed, signal=signal, control_sha256=digest)
        write(project/f'recipes/{name}.json', recipe)
        spec['subjects'].append(dict(name=name, recipe=f'recipes/{name}', argument='{recipe}/model.safetensors'))
    write(project/'benchmarks/timing.json', spec)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
