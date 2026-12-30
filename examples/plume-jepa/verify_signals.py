"""Independently reconstruct W58 scores from the earlier W55 exports."""
import argparse
import csv
from itertools import product
from pathlib import Path

import numpy as np

from spatial_access import COHORTS, products, require


def front(x):
    horizontal = np.take(x, np.arange(1, 25), axis=-1, mode='wrap')-np.take(x, np.arange(-1, 23), axis=-1, mode='wrap')
    vertical = np.take(x, np.arange(1, 25), axis=-2, mode='wrap')-np.take(x, np.arange(-1, 23), axis=-2, mode='wrap')
    return np.sqrt(horizontal**2+vertical**2)/2


def reconstruct(fields, name, train, test, degree):
    def design(width, rows):
        d = fields[width+name+'density'][rows]
        m = fields[width+name+'magnitude'][rows]
        basis = np.vander(d.ravel(), degree+1)
        return d, m, np.column_stack((basis, m.ravel()))

    _, _, x = design(train, slice(32))
    d, m, z = design(test, slice(32, None))
    y = front(fields[train][:32]).ravel()
    target = front(fields[test][32:])

    def solve(columns):
        q, r = np.linalg.qr(x[:, columns])
        return (z[:, columns] @ np.linalg.solve(r, q.T @ y)).reshape(m.shape)

    preds = [m, solve(slice(-2, None)), solve(slice(-1)), solve(slice(None)), front(d)]
    return np.sqrt(np.sum((preds-target)**2, axis=(3, 4))/np.sum(target**2, axis=(2, 3)))


def metrics(matrix, routes):
    direct, jepa = matrix
    gap = direct-jepa
    result = {}
    for i, name in enumerate(routes):
        result[name+'_direct'] = direct[i]
        result[name+'_jepa'] = jepa[i]
        result[name+'_gap'] = gap[i]
    result['gain_direct'], result['gain_jepa'] = matrix[:, 2]-matrix[:, 3]
    result['excess'] = gap[3]-gap[2]
    result['passes'] = int(gap[0] > 0 and gap[3] > 0 >= gap[2] and jepa[3] < jepa[2]
                           and 2*(gap[3]-gap[2]) > gap[0])
    return result


def check_rows(path, expected):
    with path.open() as stream:
        for row, values in zip(csv.DictReader(stream), expected, strict=True):
            require(row.keys() == values.keys(), 'Unexpected result columns.')
            for key, value in values.items():
                if isinstance(value, str):
                    require(row[key] == value, 'Unexpected '+key)
                else:
                    np.testing.assert_allclose(float(row[key]), value, atol=1e-8, rtol=1e-8)


def verify(current, previous):
    runs = products(current)
    output = runs['steps/signals', '']
    original = products(previous)['steps/predict', '']/'forecasts.npz'
    with np.load(original) as raw, np.load(runs['steps/predict', '']/'forecasts.npz') as forecasts:
        fields = dict(raw)
        require(set(fields) == set(forecasts), 'Forecast inventory changed.')
        for key, value in fields.items():
            np.testing.assert_array_equal(value, forecasts[key])
    routes = ['learned', 'affine', 'density_only', 'joint', 'neighbors']
    arms = ['direct', 'jepa']
    fits, summaries = [], []
    errors = 0
    with np.load(output/'errors.npz') as saved:
        np.testing.assert_array_equal(saved['arms'], arms)
        np.testing.assert_array_equal(saved['routes'], routes)
        np.testing.assert_array_equal(saved['ids'], np.arange(92_000_000, 92_000_064))
        splits = [('ordinary', 'sharp'), ('ordinary', 'ordinary'), ('sharp', 'sharp')]
        for cohort, (train, test), degree in product(COHORTS, splits, (3, 1)):
            seeds = COHORTS[cohort]
            np.testing.assert_array_equal(saved[cohort], seeds)
            row = dict(cohort=cohort, calibration=train, test=test, degree=degree)
            scores = saved[f'{cohort}/{train}/{test}/{degree}']
            np.testing.assert_equal(scores.shape, (len(seeds), 2, 5, 64, 2))
            errors += scores.size
            pairs = []
            for i, seed in enumerate(seeds):
                pair = np.array([reconstruct(fields, f'/{cohort}/{seed}/{arm}/', train, test, degree)
                                 for arm in arms])
                np.testing.assert_allclose(pair, scores[i], atol=1e-8, rtol=1e-8)
                pairs.append(pair.mean(-1).mean(-1))
                fits.append(dict(**row, seed=seed, **metrics(pairs[-1], routes)))
            passes = sum(metrics(np.mean(pairs[:i]+pairs[i+1:], axis=0), routes)['passes']
                         for i in range(len(pairs)))
            summaries.append(dict(**row, **metrics(np.mean(pairs, axis=0), routes),
                                  pairs=len(pairs), omissions_passed=passes))
    check_rows(output/'fits.csv', fits)
    check_rows(output/'summary.csv', summaries)
    print(f'W55 forecasts matched. Verified {errors} errors, {len(fits)} fits and {len(summaries)} summaries.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('current', type=Path)
    parser.add_argument('previous', type=Path)
    args = parser.parse_args()
    verify(args.current, args.previous)
