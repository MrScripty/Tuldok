"""Verify planning separately from training. SciPy and NumPy are test dependencies only."""
import json
from pathlib import Path

import numpy as np
import scipy
from scipy import stats

from tuldok_project import precision

ROOT = Path(__file__).parent
SEED = 20261228
TRIALS = 100_000
COUNTS = np.arange(2, 65)


def plan(differences, cost=1, target=None):
    # One already aggregated, equally weighted metric per validation fit.
    examples = [dict(difference=float(value)) for value in differences]
    return precision.plan(dict(unit='fit', status='estimated', units=len(examples), examples=examples,
                               truncated=False, pairs=[dict(keys=1)] * len(examples)), cost, target)


def verify_quantiles():
    df = COUNTS - 1
    future = np.sqrt(stats.chi2.ppf(.95, df) / df)
    pilot = np.sqrt(df / stats.chi2.ppf(.05, df))
    critical = stats.t.ppf(.975, df) / np.sqrt(COUNTS)
    errors = []
    for i, count in enumerate(COUNTS):
        values = np.arange(count)
        grid = plan(values)['grid']
        assert [row['pairs'] for row in grid] == COUNTS.tolist()
        direct = values.std(ddof=1) * critical
        for key, expected in [('half_width', direct), ('cautious_half_width', direct * pilot[i] * future)]:
            errors.append(float(np.max(abs(np.array([row[key] for row in grid]) / expected - 1))))
    assert max(errors) < 1e-8
    return max(errors)


def simulate(skew):
    rng = np.random.default_rng(SEED)

    def draw(shape):
        x = rng.standard_normal(shape)
        if skew:
            return (np.exp(x) - np.exp(.5)) / np.sqrt(np.e**2 - np.e)
        return x

    pilot = draw((TRIALS, 4)).std(axis=1, ddof=1)
    reference = plan([0, 0, 0, 2])  # sample SD 1
    results = {}
    for key in ['half_width', 'cautious_half_width']:
        remaining = np.ones(TRIALS, dtype=bool)
        misses = 0
        for row in reference['grid']:
            n = row['pairs']
            selected = remaining & (pilot * row[key] <= 1)
            count = int(selected.sum())
            if count:
                future = draw((count, n)).std(axis=1, ddof=1)
                misses += int(np.sum(stats.t.ppf(.975, n - 1) * future / np.sqrt(n) > 1))
            remaining[selected] = False
        scheduled = TRIALS - int(remaining.sum())
        results[key] = dict(scheduled=scheduled, missed=misses, fraction_all=misses / TRIALS,
                            fraction_scheduled=misses / scheduled)
    if not skew:
        assert results['cautious_half_width']['fraction_all'] <= .10
    return results


def illustrations():
    def read(key):
        return json.loads((ROOT / (key + '-results.json')).read_text())

    decoder, flow, plume = read('l3'), read('i4'), read('s2')
    training = plume['training']
    studies = [
        ('decoder', decoder['identical']['validation']['paired_differences']['mean'],
         decoder['protocol']['estimated_effective_flops_per_matrix'], .02),
        ('image', flow['panels']['validation']['differences'],
         flow['study']['estimated_effective_flops_per_series'], .0001),
        ('plume', plume['validation']['scatter_minus_gather'],
         training['effective_updates'] * training['flops_per_update'], .01),
    ]
    for name, values, total, target in studies:
        assert len(values) == 4 and total % 8 == 0
        result = plan(values, total // 8, target)
        result['at_limit'] = result.pop('grid')[-1]
        yield name, result


if __name__ == '__main__':
    print(json.dumps(dict(numpy=np.__version__, scipy=scipy.__version__, seed=SEED, trials=TRIALS,
                          maximum_relative_error=verify_quantiles(), normal=simulate(False), lognormal=simulate(True),
                          validation_examples=dict(illustrations())), indent=2))
