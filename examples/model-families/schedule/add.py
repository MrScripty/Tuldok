"""Add an evaluation to a clean recovery of the lottery study."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'lottery.json').read_bytes())
    names = {f'timing-{a}-{s}' for s in range(201, 233) for a in ('constant', 'clock')}
    if len(spec['subjects']) != 64 or {s['name'] for s in spec['subjects']} != names:
        raise ValueError('Use the complete steering lottery study.')
    methods = dict(first='First thrust', last='Last thrust', best='Best fixed target',
                   permuted='Permuted within thrust mask', uniform='Uniform thrust', learned='Learned timing')
    spec.update(title='Can a schedule explain the advantage of learned steering times?',
                metrics=[dict(id=k, title=v+' · cost saved', better='higher') for k, v in methods.items()])
    spec['cases']['count'] = 512
    spec['run']['command'][1] = 'schedule_eval.py'
    spec['run']['sources'].append('schedule_eval.py')
    with (root/'code/schedule_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('schedule_eval.py').read_bytes())
    with (benchmarks/'schedule.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
