"""Add a paired change in starting velocity and network work to Steering choice."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def add(root):
    code = root/'code'
    folder = root/'project/benchmarks'
    parent = folder/'choice.json'
    for path, digest in [
        (parent, 'b6268d285a1f373f1e9717f2e526e8895bc57b27bd28c5f0414af8fb3bd01578'),
        (code/'choices.json', '715eefa88e74303f4065b20a0b3634a2fc303246f8f791bbb226cd1b44527bf6'),
        (code/'margin_eval.py', '418e7a3c2a5978d6ad3368255899c40c6e4f0dd1ef6236aa5678a400219fd726')]:
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Use the original Steering choice recovery.')
    doc = json.loads(parent.read_bytes())
    doc['title'] = 'Do the steering choices hold at higher speed and equal network work?'
    doc['cases']['count'] = 4096
    doc['metrics'].extend(dict(m, id='equal_'+m['id'], title='Equal work · '+m['title'])
                          for m in list(doc['metrics']) if m['id'] in ('near', 'reverse', 'chosen'))
    doc['run']['command'][1] = 'shift_eval.py'
    doc['run']['sources'].remove('choice_eval.py')
    doc['run']['sources'].remove('gate_eval.py')
    for name in ('shift_eval.py', 'shift_stats.py'):
        doc['run']['sources'].append(name)
        with (code/name).open('xb') as target:
            target.write(Path(__file__).with_name(name).read_bytes())
    with (folder/'shift.json').open('x') as target:
        print(json.dumps(doc, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
