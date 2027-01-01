"""Exploratory follow-up on the two retained F8 projects. Use only trusted copies."""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

import numpy as np
from tuldok_project import v1


def attribute(base):
    root = base/'outputs'
    report = v1.compare_saved_seed_metrics(
        base/'workspace/project', root, 'reflection', ['symmetric', 'late_symmetric'],
        arms=['signal', 'constant', 'clock'], paired_change='describe', verify_inputs=True, limit=1)
    results = {}
    for arm in report['arms'][1:]:
        counts, totals, by_seed = Counter(), defaultdict(list), []
        for group in report['runs']:
            output = root/group['arms'][arm]['run_id']
            data = json.loads((output/'results.json').read_bytes())
            scores = {(r['case'], r['metric']): r['value'] for r in data['values']}
            with np.load(output/'episodes.npz') as saved:
                old, new = saved['symmetric'], saved['late_symmetric']
            for commands in (old, new):
                assert commands.shape == (1024, 10) and np.isin(commands, [-1, 0, 1]).all()
                np.testing.assert_array_equal(commands[:512], -commands[512:])
            deltas = []
            for i, (a, b) in enumerate(zip(old[:512], new[:512], strict=True)):
                key = f'pair-{i}'
                gain = scores[key, 'symmetric'] - scores[key, 'late_symmetric']
                first = np.flatnonzero(a != b)
                if first.size:
                    j = first[0]
                    change = 'start thrust' if a[j] == 0 else 'stop thrust' if b[j] == 0 else 'reverse'
                else:
                    change = 'unchanged'
                    assert gain == 0
                counts[change] += 1
                totals[change].append(gain)
                deltas.append(gain)
            by_seed.append(math.fsum(deltas)/512)
        n = len(by_seed)*512
        assert n == sum(counts.values()) == 16384
        results[arm] = dict(by_seed=by_seed, counts=dict(counts),
                            contribution={k: math.fsum(v)/n for k, v in totals.items()})
    paired = report['paired_change']
    for x, y, gain in zip(results['clock']['by_seed'], results['constant']['by_seed'], paired['by_seed'], strict=True):
        assert abs(x-y-gain) < 1e-12
    return dict(contrast=paired, arms=results)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    original, replay = map(attribute, map(Path, sys.argv[1:]))
    assert original == replay
    print(json.dumps(original, indent=2, allow_nan=False))
