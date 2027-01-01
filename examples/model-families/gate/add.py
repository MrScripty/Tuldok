"""Add an independent forecast choice to a trusted Steering cohort recovery."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def add(root):
    code = root/'code'
    folder = root/'project/benchmarks'
    doc = json.loads((folder/'cohort.json').read_bytes())
    if (sha256((code/'margin_eval.py').read_bytes()).hexdigest() !=
            '418e7a3c2a5978d6ad3368255899c40c6e4f0dd1ef6236aa5678a400219fd726'
            or [r['name'] for r in doc['subjects']] != [f'timing-clock-{s}' for s in range(301, 325)]):
        raise ValueError('Use the Steering cohort project with its original planner and 24 fits.')
    doc['title'] = 'Can a vehicle decide when to look farther on its own?'
    doc['metrics'] = [dict(id=rule+'_'+layout, title=label+' · '+name+' · cost', better='lower')
                      for rule, label in [('short', 'Two steps'), ('deep', 'Four steps'),
                                          ('reverse', 'Reversal or tie'), ('near', 'Small gap')]
                      for layout, name in [('full', '512'), ('blocks', 'Contiguous 128'), ('deal', 'Interleaved 128')]
                      if layout == 'full' or rule in ('reverse', 'near')]
    doc['run']['command'][1] = 'gate_eval.py'
    sources = doc['run']['sources']
    sources[sources.index('cohort_eval.py')] = 'gate_eval.py'
    with (code/'gate_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('gate_eval.py').read_bytes())
    with (folder/'gate.json').open('x') as target:
        print(json.dumps(doc, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
