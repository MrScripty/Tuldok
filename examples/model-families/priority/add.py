"""Extend a recovered Steering shift project with a new validation benchmark."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from priority_rules import POLICIES


def add(root):
    code = root/'code'
    folder = root/'project/benchmarks'
    parent = folder/'shift.json'
    for path, digest in [
        (parent, '4da68f40363df3f181a16dae77b8835389979c919cb950fbe7485f52c2dc9a69'),
        (code/'choices.json', '715eefa88e74303f4065b20a0b3634a2fc303246f8f791bbb226cd1b44527bf6'),
        (code/'margin_eval.py', '418e7a3c2a5978d6ad3368255899c40c6e4f0dd1ef6236aa5678a400219fd726')]:
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Use the original Steering shift recovery.')
    doc = json.loads(parent.read_bytes())
    doc['title'] = 'Can forecast priority rescue steering under the same budget?'
    doc['metrics'] = doc['metrics'][:2] + [
        dict(id=key, title=key.replace('_', ' ').capitalize()+' · cost', better='lower')
        for key in POLICIES]
    doc['run']['command'][1] = 'priority_eval.py'
    for name in ('shift_eval.py', 'shift_stats.py'):
        doc['run']['sources'].remove(name)
    for name in ('priority_eval.py', 'priority_rules.py'):
        doc['run']['sources'].append(name)
        with (code/name).open('xb') as target:
            target.write(Path(__file__).with_name(name).read_bytes())
    with (folder/'priority.json').open('x') as target:
        print(json.dumps(doc, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
