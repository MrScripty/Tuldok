"""Fixed-panel calibration. SciPy and NumPy are used only for independent verification."""
import json
import random

import numpy as np
import scipy
from scipy import stats

from tuldok_project import study_runs, uncertainty

STUDIES = 10_000
SEED = 20261228


def endpoints(values, method):
    def score(side, seed, value):
        name = f'{side}-{seed}'
        fit = dict(seed=seed, continued=False, run=name, design_sha256=side)
        return study_runs.Panel(dict(fit=fit, training_runs=[name]), {('fixed', ()): (float(value), None)})

    pairs = [(score('left', i, 0), score('right', i, effect)) for i, effect in enumerate(values)]
    study = study_runs.Study(dict(cases=dict(count=1)), pairs)
    interval = uncertainty.analyse(study, unit='fit', interval_method=method)['interval']
    return interval['low'], interval['high']


def check_endpoints():
    errors = []
    for n in range(2, 65):
        baseline = np.arange(n, dtype=float) / n
        candidate = baseline + np.cos(baseline * 7) - 0.125
        oracle = stats.ttest_rel(candidate, baseline).confidence_interval()
        actual = endpoints(candidate - baseline, 'paired-t')
        errors.append(max(abs(actual[0] - oracle.low), abs(actual[1] - oracle.high)))
    if not max(errors) < 1e-9:
        raise ValueError('Check paired endpoints against SciPy.')
    return float(max(errors))


def measure(samples):
    n = samples.shape[1]
    # Each bootstrap call starts the same deterministic sequence on its sorted sample.
    rng = random.Random(20261119)
    draws = [rng.choices(range(n), k=n) for _ in range(2000)]
    weights = np.stack([np.bincount(row, minlength=n) for row in draws]) / n
    counts = {'bootstrap': 0, 'paired-t': 0}
    for batch in np.array_split(samples, 40):
        means = np.sort(batch, axis=1) @ weights.T
        low, high = np.quantile(means, [0.025, 0.975], axis=1)
        np.testing.assert_allclose([low[0], high[0]], endpoints(batch[0], 'bootstrap'), rtol=0, atol=1e-12)
        counts['bootstrap'] += int(np.count_nonzero((low <= 0) & (high >= 0)))
        actual = np.asarray([endpoints(row, 'paired-t') for row in batch])
        reference = stats.ttest_1samp(batch, popmean=0, axis=1).confidence_interval()
        np.testing.assert_allclose(actual, np.column_stack(reference), rtol=0, atol=1e-9)
        counts['paired-t'] += int(np.count_nonzero((actual[:, 0] <= 0) & (actual[:, 1] >= 0)))
    return counts


if __name__ == '__main__':
    generator = np.random.default_rng(SEED)
    report = dict(seed=SEED, studies_per_condition=STUDIES, numpy=np.__version__, scipy=scipy.__version__,
                  max_endpoint_error_2_to_64=check_endpoints(), coverage=[])
    passed = True
    for size in (2, 4, 8, 32):
        shape = STUDIES, size
        normal = measure(generator.normal(size=shape))
        skewed = measure(generator.exponential(size=shape) - 1)
        report['coverage'].append(dict(fit_pairs=size, normal=normal, shifted_exponential=skewed))
        passed &= 0.935 <= normal['paired-t'] / STUDIES <= 0.965
        if size <= 4:
            passed &= normal['paired-t'] > normal['bootstrap']
    print(json.dumps(report, indent=2, allow_nan=False))
    if not passed:
        raise SystemExit('Normal-model coverage missed the predeclared target.')
