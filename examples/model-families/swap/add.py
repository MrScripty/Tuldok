"""Make a portable, committed panel of matched steering interventions."""
import json
from pathlib import Path
import sys

import numpy as np

from tuldok_project import v1


def scenarios(outputs):
    verified = v1.verify_saved_benchmark_inputs(outputs, 'feedback')
    rows = [row for row in verified['products'] if row['run_id'] in verified['roots']]
    expected = {f'timing-{arm}-{seed}' for seed in range(201, 233) for arm in ('constant', 'clock')}
    if len(rows) != 64 or {r['subject'] for r in rows} != expected or len({r['commit'] for r in rows}) != 1:
        raise ValueError('Use the complete F10 panel from a single commit.')
    panel = {}
    for row in rows:
        with np.load(outputs/row['run_id']/'episodes.npz') as data:
            planned, skipped = data['zero'], data['once']
        for a in (planned, skipped):
            if (a.shape != (1024, 10) or not np.isin(a, [-1, 0, 1]).all()
                    or not np.array_equal(a[:512], -a[512:])):
                raise ValueError('Expected ten reflected decisions.')
        changed = planned != skipped
        first = np.where(changed.any(1), changed.argmax(1), 10)
        i = np.where(first < 10)[0]
        if np.any(skipped[i, first[i]] != 0):
            raise ValueError('Expected one suppressed thrust at the first difference.')
        panel[row['subject']] = dict(first=first[:512].tolist(), actions=planned[:512].tolist())
    return dict(commit=rows[0]['commit'], panel=panel)


def add(root, outputs):
    scenarios_doc = scenarios(outputs)
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'feedback.json').read_bytes())
    names = [row['name'] for row in spec['subjects']]
    if len(names) != 64 or set(names) != set(scenarios_doc['panel']) or spec['cases']['count'] != 512:
        raise ValueError('Use the completed steering feedback project.')
    spec.update(title='Who responds to the omitted thrust?',
                metrics=[dict(id=f'{arm}_{action}', title=f'{arm} source, {action}', better='lower')
                         for arm in ('constant', 'clock') for action in ('deliver', 'omit')])
    spec['run']['command'][1] = 'swap_eval.py'
    spec['run']['sources'] = ['coasting_eval.py', 'common.py', 'timing.py', 'control.py',
                              'swap_eval.py', 'scenarios.json']
    with (root/'code/swap_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('swap_eval.py').read_bytes())
    with (root/'code/scenarios.json').open('x') as target:
        print(json.dumps(scenarios_doc, sort_keys=True, separators=(',', ':')), file=target)
    with (benchmarks/'swap.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(*map(Path, sys.argv[1:]))
