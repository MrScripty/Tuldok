"""W58. Measure the extra predictive value of learned magnitude at a single cell."""
from pathlib import Path
import sys

import numpy as np

from pattern_scores import ARMS, gradient, write


ROUTES = ('learned', 'affine', 'density_only', 'joint', 'neighbors')
CALIBRATION = 32


def predict(train, test, degree):
    """Return all five forecasts. Only the training tuple contains a target."""
    density, magnitude, target = train
    future_density, future_magnitude = test
    columns = [density**k for k in range(1, degree+1)]
    future = [future_density**k for k in range(1, degree+1)]

    def regress(inputs, query):
        design = np.stack([np.ones_like(target), *inputs], axis=-1).reshape(target.size, -1)
        weights, _, rank, _ = np.linalg.lstsq(design, target.ravel(), rcond=None)
        if rank != design.shape[1]:
            raise ValueError('Calibration predictors must have full rank.')
        return weights[0] + np.stack(query, axis=-1) @ weights[1:]

    return np.stack([future_magnitude, regress([magnitude], [future_magnitude]),
                     regress(columns, future), regress([*columns, magnitude], [*future, future_magnitude]),
                     gradient(future_density)])


def assess(fields, cohort, seed, arm, calibration, width, degree):
    def pair(domain, rows):
        prefix = f'{domain}/{cohort}/{seed}/{arm}/'
        return [fields[prefix+key][rows] for key in ('density', 'magnitude')]

    train = slice(None, CALIBRATION)
    test = slice(CALIBRATION, None)
    fitted = predict((*pair(calibration, train), gradient(fields[calibration][train])),
                     pair(width, test), degree)
    target = gradient(fields[width][test])
    norms = np.linalg.norm(target, axis=(-2, -1))
    if not np.all(norms > 0) or not np.isfinite(fitted).all():
        raise ValueError('Need finite predictions and nonzero fronts.')
    return np.linalg.norm(fitted-target, axis=(-2, -1))/norms


def report(means):
    direct, jepa = means
    row = {}
    for key, a, b in zip(ROUTES, direct, jepa, strict=True):
        row.update({key+'_direct': a, key+'_jepa': b, key+'_gap': a-b})
    row['gain_direct'] = row['density_only_direct']-row['joint_direct']
    row['gain_jepa'] = row['density_only_jepa']-row['joint_jepa']
    row['excess'] = row['gain_jepa']-row['gain_direct']
    row['passes'] = int(row['learned_gap'] > 0 and row['joint_gap'] > 0 and
                        row['density_only_gap'] <= 0 and row['gain_jepa'] > 0 and
                        row['excess'] > row['learned_gap']/2)
    return row


def analyse(path, output):
    with np.load(path) as raw:
        fields = dict(raw)
    np.testing.assert_array_equal(fields['ids'], np.r_[91_000_000:91_000_032, 92_000_000:92_000_064])
    saved = dict(ids=fields['ids'][CALIBRATION:], routes=ROUTES, arms=ARMS)
    fits, summary = [], []
    for cohort, count in [('six', 6), ('twelve', 12)]:
        seeds = saved[cohort] = fields[cohort]
        if len(seeds) != count or len(np.unique(seeds)) != count:
            raise ValueError('Incomplete or repeated seeds.')
        for calibration, width in [('ordinary', 'sharp'), ('ordinary', 'ordinary'), ('sharp', 'sharp')]:
            for degree in (3, 1):
                context = dict(cohort=cohort, calibration=calibration, test=width, degree=degree)
                key = f'{cohort}/{calibration}/{width}/{degree}'
                saved[key] = np.array([[assess(fields, cohort, seed, arm, calibration, width, degree)
                                        for arm in ARMS] for seed in seeds])
                means = saved[key].mean(axis=(-1, -2))
                for seed, values in zip(seeds, means, strict=True):
                    fits.append(dict(**context, seed=seed, **report(values)))
                passed = sum(report(np.delete(means, i, axis=0).mean(0))['passes'] for i in range(count))
                summary.append(dict(**context, **report(means.mean(0)), omissions_passed=passed, pairs=count))
    write(output/'fits.csv', fits)
    write(output/'summary.csv', summary)
    np.savez(output/'errors.npz', **saved)


if __name__ == '__main__':
    analyse(Path(sys.argv[1]), Path(sys.argv[2]))
