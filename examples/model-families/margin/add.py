"""Register a validation benchmark on an existing Steering packing project."""
import json
from pathlib import Path
import sys


def add(root):
    folder = root/'project/benchmarks'
    doc = json.loads((folder/'depth.json').read_bytes())
    if [r['name'] for r in doc['subjects']] != [f'timing-clock-{s}' for s in range(301, 325)]:
        raise ValueError('Use the complete countdown panel from Steering depth.')
    labels = dict(short='Two steps', deep='Four steps', close='Small gaps', far='Large gaps',
                  random='Random allocation', uniform='Expected random allocation')
    doc.update(title='Which steering decisions deserve extra predictions?',
               cases=dict(count=2048, split='validation'),
               metrics=[dict(id=k, title=v+' · cost', better='lower') for k, v in labels.items()])
    doc['run']['command'][1] = 'margin_eval.py'
    doc['run']['sources'].remove('depth_eval.py')
    doc['run']['sources'].append('margin_eval.py')
    with (root/'code/margin_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('margin_eval.py').read_bytes())
    with (folder/'margin.json').open('x') as target:
        print(json.dumps(doc, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
