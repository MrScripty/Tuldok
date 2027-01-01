"""Add a closed-loop steering intervention to the retained reflection project."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'reflection.json').read_bytes())
    subjects = [row['name'] for row in spec['subjects']]
    expected = {f'timing-{arm}-{seed}' for seed in range(201, 233) for arm in ('constant', 'clock')}
    if len(subjects) != 64 or set(subjects) != expected or spec['cases']['count'] != 512:
        raise ValueError('Use the 32 pairs of the reflection study.')
    metrics = dict(zero='Zero', late='Late', gate='Late coast decision', direction='Late thrust direction',
                   veto='Suppress thrust', once='Suppress thrust once')
    spec.update(title='When steering policies coast',
                metrics=[dict(id=k, title=v, better='lower') for k, v in metrics.items()])
    spec['run']['command'][1] = 'coasting_eval.py'
    spec['run']['sources'] = ['coasting_eval.py', 'common.py', 'timing.py', 'control.py']
    with (root/'code/coasting_eval.py').open('xb') as f:
        f.write(Path(__file__).with_name('coasting_eval.py').read_bytes())
    with (benchmarks/'coasting.json').open('x') as f:
        print(json.dumps(spec, indent=2), file=f)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
