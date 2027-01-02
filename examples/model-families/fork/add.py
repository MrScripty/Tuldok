"""Add a forecast comparison on the existing countdown fits."""
import json
from pathlib import Path
import sys


def add(root):
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'transfer.json').read_bytes())
    spec['title'] = 'Can one simulation compare both complete steering paths?'
    source = 'fork_eval.py'
    spec['run']['sources'] = ['coasting_eval.py', 'common.py', 'control.py', 'timing.py',
                              'lookahead_eval.py', 'margin_eval.py', source]
    spec['run']['command'][1] = source
    spec['metrics'] = spec['metrics'][:2]+[dict(id='complete', title='Complete forecast · cost', better='lower')]
    with (root/'code'/source).open('xb') as target:
        target.write(Path(__file__).with_name(source).read_bytes())
    with (benchmarks/'fork.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
