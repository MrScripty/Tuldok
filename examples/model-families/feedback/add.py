"""Add only the feedback benchmark to a completed steering coasting study."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'coasting.json').read_bytes())
    subjects = [row['name'] for row in spec['subjects']]
    expected = {f'timing-{arm}-{i}' for i in range(201, 233) for arm in ('constant', 'clock')}
    if len(subjects) != 64 or set(subjects) != expected or spec['cases']['count'] != 512:
        raise ValueError('Use the complete 32 pairs from the coasting study.')
    metrics = dict(zero='Original commands', once='Immediate feedback', delay1='Hold one command',
                   delay3='Hold three commands', frozen='Hold all remaining commands')
    spec.update(title='Feedback after suppressing thrust',
                metrics=[dict(id=k, title=v, better='lower') for k, v in metrics.items()])
    spec['run']['command'][1] = 'feedback_eval.py'
    spec['run']['sources'].append('feedback_eval.py')
    with (root/'code/feedback_eval.py').open('xb') as f:
        f.write(Path(__file__).with_name('feedback_eval.py').read_bytes())
    with (benchmarks/'feedback.json').open('x') as f:
        print(json.dumps(spec, indent=2), file=f)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
