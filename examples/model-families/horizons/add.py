"""Add the horizon benchmark to a private copy of the crossed steering study."""
import json
from pathlib import Path
import sys


def add(root):
    folder = root/'project/benchmarks'
    spec = json.loads((folder/'sources.json').read_bytes())
    if len(spec['subjects']) != 128 or not (root/'code/planner.py').is_file():
        raise ValueError('Use the full crossed steering study with its pilot planner.')
    metrics = dict(late='Correct clock', reverse='Reversed clock', frozen='Frozen clock',
                   regret='First action regret', flipped='First action regret with reversed clock')
    spec.update(title='Steering with a changed clock',
                metrics=[dict(id=k, title=v, better='lower') for k, v in metrics.items()])
    run = spec['run']
    run['command'][1] = 'horizon_eval.py'
    run['sources'] = ['horizon_eval.py', 'common.py', 'sources.py', 'control.py', 'planner.py']
    with (root/'code/horizon_eval.py').open('xb') as f:
        f.write(Path(__file__).with_name('horizon_eval.py').read_bytes())
    with (folder/'horizons.json').open('x') as f:
        print(json.dumps(spec, indent=2), file=f)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
