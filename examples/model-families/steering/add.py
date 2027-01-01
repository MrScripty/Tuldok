"""Add two evaluators to a private copy of the model-family pilot."""
import json
from pathlib import Path
import sys


def add(root):
    here = Path(__file__).resolve().parent
    directory = root/'project/benchmarks'
    original = json.loads((directory/'control.json').read_bytes())
    if [item['name'] for item in original['subjects']] != ['control-s17', 'control-s29']:
        raise ValueError('Use the two-seed pilot.')
    for name in ('steering_eval.py', 'planner.py'):
        with (root/'code'/name).open('xb') as target:
            target.write((here/name).read_bytes())
    for panel, count in [('original', 128), ('repeat', 256)]:
        spec = original.copy()
        spec['title'] = f'Steering cost above optimal · {panel} panel'
        spec['cases'] = dict(count=count, split='test')
        spec['metrics'] = [dict(id=key, title=title, better='lower') for key, title in [
            ('policy', 'Learned policy'), ('rounded', 'Rounded feedback'), ('optimal', 'Discrete optimum'),
            ('excess', 'Excess cost'), ('early', 'First ten actions'), ('late', 'Last ten actions'),
            ('difference', 'Policy minus rounded')]]
        spec['run'] = dict(original['run'],
                           command=['python', 'steering_eval.py', '{subject}', '{subject.name}',
                                    '{benchmark.name}', '{output}'],
                           sources=['steering_eval.py', 'planner.py', 'common.py', 'control.py'])
        with (directory/f'steering-{panel}.json').open('x') as stream:
            print(json.dumps(spec, indent=2), file=stream)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
