"""Add the reflection benchmark to the committed timing study without changing a fit."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'timing.json').read_bytes())
    spec['subjects'] = [s for s in spec['subjects'] if s['name'].startswith(('timing-clock-', 'timing-constant-'))]
    expected = {f'timing-{kind}-{i}' for i in range(201, 233) for kind in ('clock', 'constant')}
    if len(spec['subjects']) != 64 or {s['name'] for s in spec['subjects']} != expected:
        raise ValueError('Start with the 32 timing pairs.')
    metrics = dict(zero='Zero', centered='Zero with origin correction', symmetric='Zero with reflection',
                   late='Late reading', late_centered='Late with origin correction',
                   late_symmetric='Late with reflection')
    spec.update(title='Steering under reflection', metrics=[dict(id=k, title=v, better='lower') for k, v in metrics.items()])
    spec['run']['command'][1] = 'reflection_eval.py'
    spec['run']['sources'] = ['reflection_eval.py', 'common.py', 'timing.py', 'control.py']
    with (root/'code/reflection_eval.py').open('xb') as f:
        f.write(Path(__file__).with_name('reflection_eval.py').read_bytes())
    with (benchmarks/'reflection.json').open('x') as f:
        print(json.dumps(spec, indent=2), file=f)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
