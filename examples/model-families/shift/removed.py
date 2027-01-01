"""Post hoc decomposition of the effect of clipping exclusive forecast requests."""
import json
from pathlib import Path
import sys

import numpy as np

from tuldok_project import v1


def decompose(directory, pin, report):
    trace = v1.verify_saved_benchmark_inputs(directory, 'shift', expect=pin)
    records = report['records']
    assert {r['evaluation'] for r in records.values()} == set(trace['roots'])
    result = {}
    for speed in ('base', 'fast'):
        groups = {}
        for assigned in ('near', 'reverse'):
            rows = [r for r in records.values() if r['rule'] == assigned]
            data = {key: dict(removed=0, changed=0, helped=0, hurt=0, saved=0., lost=0.)
                    for key in ('near', 'reverse')}
            raw = matched = 0.
            for row in rows:
                with np.load(directory/row['evaluation']/'episodes.npz') as archive:
                    for j, panel in enumerate(row['panels'][speed]):
                        label = f'{speed}-{720601+j}-'
                        costs = panel['costs']
                        raw += costs['near']-costs['reverse']
                        matched += costs['equal_near']-costs['equal_reverse']
                        for key, counts in data.items():
                            original, capped = label+key+'_', label+'equal_'+key+'_'
                            removed = archive[original+'extended'] & ~archive[capped+'extended']
                            changed = (archive[original+'actions'] != archive[capped+'actions']).any(axis=1)
                            gain = archive[capped+'cost']-archive[original+'cost']
                            assert not changed[~removed].any() and not gain[~changed].any()
                            assert abs(gain.sum()-(costs['equal_'+key]-costs[key])) < 1e-10
                            counts['removed'] += int(removed.sum())
                            counts['changed'] += int(changed.sum())
                            counts['helped'] += int((gain > 0).sum())
                            counts['hurt'] += int((gain < 0).sum())
                            counts['saved'] += float(gain[gain > 0].sum())
                            counts['lost'] -= float(gain[gain < 0].sum())
            left, right = data['near'], data['reverse']
            assert abs(matched-raw-(left['saved']-left['lost'])+(right['saved']-right['lost'])) < 1e-10
            groups[assigned] = dict(fits=len(rows), raw=raw, matched=matched, removed=data)
        summary = report['summary']['speeds'][speed]
        for mode, key in [('natural', 'raw'), ('equal', 'matched')]:
            full = summary[mode]['decision']['full']
            assert abs(full['over_near']*49152-groups['reverse'][key]) < 1e-10
            assert abs(full['over_reverse']*49152+groups['near'][key]) < 1e-10
        result[speed] = groups
    assert v1.verify_saved_benchmark_inputs(directory, 'shift', expect=pin) == trace
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    print(json.dumps(decompose(Path(sys.argv[1]), sys.argv[2], json.loads(Path(sys.argv[3]).read_bytes())),
                     indent=2, allow_nan=False))
