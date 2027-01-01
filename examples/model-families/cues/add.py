"""Add an evaluation to a clean recovery of the schedule study."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'schedule.json').read_bytes())
    names = {f'timing-{a}-{s}' for s in range(201, 233) for a in ('constant', 'clock')}
    if len(spec['subjects']) != 64 or {s['name'] for s in spec['subjects']} != names:
        raise ValueError('Use the complete steering schedule study.')
    methods = dict(intact='Own state', position='Exchange position', velocity='Exchange velocity',
                   joint='Exchange both cues')
    spec.update(title='Does the steering veto use position or velocity?',
                metrics=[dict(id=k, title=v+' · cost saved', better='higher') for k, v in methods.items()])
    spec['cases']['count'] = 512
    spec['run']['command'][1] = 'cues_eval.py'
    spec['run']['sources'].remove('schedule_eval.py')
    spec['run']['sources'].append('cues_eval.py')
    with (root/'code/cues_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('cues_eval.py').read_bytes())
    with (benchmarks/'cues.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
