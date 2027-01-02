"""Extend the recovered Steering fork project with a new validation benchmark."""
import json
from pathlib import Path
import sys


def add(root):
    folder = root/'project/benchmarks'
    spec = json.loads((folder/'fork.json').read_bytes())
    spec['title'] = 'Does feedback preserve the steering forecast advantage after a push?'
    source = 'impulse_eval.py'
    spec['run']['sources'].append(source)
    spec['run']['command'][1] = source
    spec['metrics'] = [
        dict(id=f'{mode}_{depth}', title=f'{label} · {length} cost', better='lower')
        for mode, label in [('clean', 'Clean'), ('fixed', 'Fixed commands'), ('live', 'Feedback')]
        for depth, length in [('deep', 'four-command'), ('complete', 'complete')]]
    with (root/'code'/source).open('xb') as target:
        target.write(Path(__file__).with_name(source).read_bytes())
    with (folder/'impulse.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
