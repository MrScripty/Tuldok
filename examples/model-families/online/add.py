"""Register an online steering evaluation against the retained fits."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'scale.json').read_bytes())
    names = {f'timing-{a}-{s}' for s in range(201, 233) for a in ('constant', 'clock')}
    if len(spec['subjects']) != 64 or {s['name'] for s in spec['subjects']} != names:
        raise ValueError('Use the complete Steering scale study.')
    methods = dict(intact='Original veto', near='Nearby position', cheap='Immediate saving',
                   both='Both conditions', last='Last step', random='Matched random rate')
    spec.update(title='Can the controller recognize a missed chance to coast?',
                metrics=[dict(id=k, title=v+' · cost saved', better='higher') for k, v in methods.items()])
    spec['run']['command'][1] = 'online_eval.py'
    spec['run']['sources'].remove('scale_eval.py')
    spec['run']['sources'].append('online_eval.py')
    with (root/'code/online_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('online_eval.py').read_bytes())
    with (benchmarks/'online.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
