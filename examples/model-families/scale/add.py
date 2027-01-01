"""Add the scale benchmark to a recovered Steering cues study."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'cues.json').read_bytes())
    names = {f'timing-{a}-{s}' for s in range(201, 233) for a in ('constant', 'clock')}
    if len(spec['subjects']) != 64 or {s['name'] for s in spec['subjects']} != names:
        raise ValueError('Use the complete Steering cues study.')
    methods = dict(intact='Own state', equal_x='Equal distance in position', equal_v='Equal distance in velocity',
                   local_x='Local spread in position', local_v='Local spread in velocity')
    spec.update(title='Does the size of the change explain the steering result?',
                metrics=[dict(id=k, title=v+' · cost saved', better='higher') for k, v in methods.items()])
    spec['run']['command'][1] = 'scale_eval.py'
    spec['run']['sources'].remove('cues_eval.py')
    spec['run']['sources'].append('scale_eval.py')
    with (root/'code/scale_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('scale_eval.py').read_bytes())
    with (benchmarks/'scale.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
