"""Cross-check full gains and assignment ranks with the parent study's own totals."""
from itertools import combinations
import json
from math import isclose
from pathlib import Path
import sys

import numpy as np


def read(path):
    return json.loads(Path(path).read_bytes())


def verify(study, replay, parent):
    first, second = read(study), read(replay)
    ids = list(first.pop('evaluations').values())+list(second.pop('evaluations').values())
    assert len(ids) == len(set(ids)) == 48 and first == second
    for speed, result in first['summary'].items():
        by_seed = read(parent)['records']
        matrix = []
        flags = []
        for seed in range(301, 325):
            row = by_seed[str(seed)]
            flags.append(row['rule'] == 'reverse')
            assert row['fit'] == first['fits'][str(seed)]
            matrix.append([[p['costs']['order_'+g]-p['costs']['close_'+g] for g in ('near', 'reverse')]
                           for p in row['panels'][speed]])
        data = np.asarray(matrix)/512
        which = np.asarray(flags)
        effects = []
        for i in range(29):
            keep = np.arange(24) != i
            current = data[:, np.arange(4) != i-24].mean(axis=1)
            b, a = current[keep & which].mean(axis=0)
            d, c = current[keep & ~which].mean(axis=0)
            effects.append([(a+c-b-d)/2, (a+b-c-d)/2, a+d-b-c, a-d])
        checks = np.array(effects)
        for j, key in enumerate(('rule', 'group', 'interaction', 'gap')):
            np.testing.assert_allclose(checks[-1, j], result['effects'][key], atol=1e-12, rtol=0)
            np.testing.assert_allclose([min(checks[:, j]), max(checks[:, j])],
                                       result['sensitivities'][key], atol=1e-12, rtol=0)
        assert (checks[:, 0] > abs(checks[:, 1])).all() == (result['dominant'] == 'rule')
        assert isclose(sum(result['replacements'].values()), a-d, abs_tol=1e-12, rel_tol=0)
        # Enumerate with the original totals using floating-point sums.
        gains = data.mean(axis=1)
        delta = gains[:, 1]-gains[:, 0]
        total = gains[:, 0].sum()
        actual = (total+delta[which].sum())/24
        reference = np.fromiter(((total+sum(v))/24 for v in combinations(delta, 8)), dtype=float)
        assert len(reference) == 735471
        ranks = result['assignments']
        assert ranks['below'] == int((reference < actual).sum())
        assert ranks['above'] == int((reference > actual).sum())
        np.testing.assert_allclose([reference.mean(), actual], [ranks['mean'], ranks['assigned']], atol=1e-12, rtol=0)
    return first['summary']


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to check the two copies.')
    print(json.dumps(verify(*sys.argv[1:]), indent=2, allow_nan=False))
