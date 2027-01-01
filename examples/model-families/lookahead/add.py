"""Register the fresh-panel test in a restored Steering online project."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'online.json').read_bytes())
    names = {f'timing-{a}-{s}' for s in range(201, 233) for a in ('constant', 'clock')}
    if len(spec['subjects']) != 64 or {s['name'] for s in spec['subjects']} != names:
        raise ValueError('Use the complete Steering online study.')
    labels = dict(intact='Original veto', cheap='Immediate saving', lookahead='Two steps', matched='Matched rate')
    spec.update(title='Does one more steering prediction prevent costly coasts?',
                metrics=[dict(id=k, title=v+' · cost saved', better='higher') for k, v in labels.items()])
    spec['cases']['count'] = 2048
    spec['run']['command'][1] = 'lookahead_eval.py'
    spec['run']['sources'] = ['coasting_eval.py', 'common.py', 'control.py', 'timing.py', 'lookahead_eval.py']
    with (root/'code/lookahead_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('lookahead_eval.py').read_bytes())
    with (benchmarks/'lookahead.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
