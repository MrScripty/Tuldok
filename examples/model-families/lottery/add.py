"""Add a CPU benchmark to a recovered steering veto study without changing fits."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'veto.json').read_bytes())
    names = {f'timing-{a}-{s}' for s in range(201, 233) for a in ('constant', 'clock')}
    if (len(spec['subjects']) != 64 or {s['name'] for s in spec['subjects']} != names
            or spec['cases']['count'] != 512):
        raise ValueError('Use the complete steering veto study.')
    methods = dict(lottery='Random eligible starts and steps', selected='Learned starts and random steps',
                   learned='Learned starts and steps')
    spec.update(title='Can the late veto beat equally frequent random skips?',
                metrics=[dict(id=k, title=v+' · cost saved', better='higher') for k, v in methods.items()])
    spec['cases']['count'] = 1024
    spec['run']['command'][1] = 'lottery_eval.py'
    spec['run']['sources'] = ['coasting_eval.py', 'common.py', 'control.py', 'timing.py',
                              'feedback_eval.py', 'lottery_eval.py']
    with (root/'code/lottery_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('lottery_eval.py').read_bytes())
    with (benchmarks/'lottery.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
