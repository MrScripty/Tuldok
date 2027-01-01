"""Summarize the two checked F18 replays, counting each fit once."""
import json
from pathlib import Path
import sys

import numpy as np

from endings import ARMS, EPS, SEEDS, signs


def describe(values):
    if len(values) != len(SEEDS) or not np.isfinite(values).all():
        raise ValueError('Expected one finite value per fit.')
    removed = (values.sum()-values)/(len(values)-1)
    return dict(mean=float(values.mean()), signs=signs(values),
                omit_one=[float(removed.min()), float(removed.max())])


def summary(first, second):
    for item in (first, second):
        if len(set(item['producers'])) != 128:
            raise ValueError('Incomplete producer set.')
    if set(first['producers']) & set(second['producers']) or first['inventory'] == second['inventory']:
        raise ValueError('Use two separately recovered copies.')
    if first['results'] != second['results']:
        raise ValueError('Numerical results diverged.')
    arms = {}
    for arm in ARMS:
        rows = first['results'][arm]
        scores = {}
        for base in ('cheap', 'intact'):
            effects = {k: np.array([r[base][k] for r in rows])
                       for k in ('prefix', 'remaining', 'response', 'best', 'actual', 'saved')}
            np.testing.assert_allclose(effects['prefix']+effects['remaining'], effects['best'], atol=1e-12, rtol=0)
            np.testing.assert_allclose(effects['best']+effects['response'], effects['actual'], atol=1e-12, rtol=0)
            np.testing.assert_allclose(effects['actual'], effects['saved'], atol=1e-5, rtol=0)
            scores[base] = {k: describe(v) for k, v in effects.items()}
        for key in ('vs_two', 'vs_intact', 'ideal_gain'):
            scores[key] = describe(np.array([r[key] for r in rows]))
        scores['panels_vs_two'] = np.mean([r['by_panel'] for r in rows], axis=0).tolist()
        scores['changed'] = sum(r['changes'] for r in rows)
        scores['excess_penalty'] = describe(np.array([r['ideal_gain']-r['vs_two'] for r in rows]))

        def losses(rule):
            return [seed for seed, r in zip(SEEDS, rows, strict=True)
                    if (r['vs_intact'] if rule == 'minimum' else r['intact']['actual']) < -EPS]
        scores['minimum_losses'] = losses('minimum')
        scores['two_step_losses'] = losses('two')
        scores['new_losses'] = sorted(set(scores['minimum_losses']) - set(scores['two_step_losses']))
        arms[arm] = scores
    cases = {}
    for seed, n in [(202, 154), (228, 335), (208, 6), (214, 9), (224, 114)]:
        base = 'cheap' if seed in (202, 228) else 'intact'
        row = first['results']['clock'][seed-201][base]
        if row['lost'] != n or sum(row['optimal_on_losses']) != n:
            raise ValueError('Did not recover the recorded A73 loss counts.')
        panel, offset = divmod(row['worst'], 512)
        cases[str(seed)] = dict(row, comparator=base, case=f'p{717201+panel}-{offset}')
    clock = arms['clock']
    prefer = (clock['vs_two']['mean'] > EPS and clock['vs_two']['omit_one'][0] > EPS
              and len(clock['minimum_losses']) < 3 and not clock['new_losses'])
    return dict(inventories=[first['inventory'], second['inventory']], arms=arms, selected=cases, prefer=prefer)


if __name__ == '__main__':
    report = summary(*(json.loads(Path(p).read_bytes()) for p in sys.argv[1:]))
    print(json.dumps(report, indent=2, allow_nan=False))
