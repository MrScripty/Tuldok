"""Add a validation study to a trusted Steering latency recovery."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def add(root):
    code = root/'code'
    folder = root/'project/benchmarks'
    doc = json.loads((folder/'margin.json').read_bytes())
    if (sha256((code/'margin_eval.py').read_bytes()).hexdigest() !=
            '418e7a3c2a5978d6ad3368255899c40c6e4f0dd1ef6236aa5678a400219fd726'
            or [r['name'] for r in doc['subjects']] != [f'timing-clock-{s}' for s in range(301, 325)]):
        raise ValueError('Use the Steering latency project with its original planner and 24 fits.')
    doc.update(title='Can unrelated vehicles change a steering decision?',
               cases=dict(count=2048, split='validation'))
    doc['metrics'] = [dict(id=rule+'_'+layout, title=label+' · '+name+' · cost', better='lower')
                      for rule, label in [('short', 'Two steps'), ('deep', 'Four steps'), ('group', 'At least four')]
                      for layout, name in [('full', '512'), ('blocks', 'Contiguous 128'), ('deal', 'Interleaved 128')]]
    doc['run']['command'][1] = 'cohort_eval.py'
    doc['run']['sources'].append('cohort_eval.py')
    with (code/'cohort_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('cohort_eval.py').read_bytes())
    with (folder/'cohort.json').open('x') as target:
        print(json.dumps(doc, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
