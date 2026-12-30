"""Check W59 against the parent forecasts and a direct joint QR solve."""
import argparse
import csv
from itertools import product
from pathlib import Path

import numpy as np

from spatial_access import COHORTS, WIDTHS, products, require


def front(x):
    def difference(axis):
        return np.take(x, range(1, 25), axis=axis, mode='wrap')-np.take(x, range(-1, 23), axis=axis, mode='wrap')
    return np.sqrt(difference(-1)**2+difference(-2)**2)/2


def reconstruct(fields, name, degree):
    models = []
    test = []
    for domain in WIDTHS:
        density, signal = (fields[domain+name+key] for key in ('density', 'magnitude'))
        x = np.vander(density[:32].ravel(), degree+1)
        z = signal[:32].ravel()
        target = front(fields[domain][:32]).ravel()
        q, r = np.linalg.qr(np.column_stack((x, z)))
        beta = np.linalg.solve(r, q.T@target)
        signal_curve = np.linalg.solve(r[:-1, :-1], q[:, :-1].T@z)
        # Recover A from the original joint fit instead of fitting A separately.
        models.append((beta[:-1]+beta[-1]*signal_curve, signal_curve, beta[-1]))
        test.append((np.vander(density[32:].ravel(), degree+1), signal[32:], front(fields[domain][32:])))
    errors = []
    for x, signal, truth in test:
        routes = []
        for a, b, w in product(models, repeat=3):
            pred = (x@(a[0]-w[2]*b[1])).reshape(signal.shape)+w[2]*signal
            routes.append(np.sqrt(((truth-pred)**2).sum((2, 3))/(truth**2).sum((2, 3))))
        errors.append(routes)
    return np.asarray(errors), [model[2] for model in models]


def check(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=1e-8, rtol=1e-8, equal_nan=False)


def check_csv(path, rows):
    with path.open() as stream:
        for actual, expected in zip(csv.DictReader(stream), rows, strict=True):
            require(actual.keys() == expected.keys(), 'Unexpected CSV columns.')
            for key, value in expected.items():
                if isinstance(value, str):
                    require(actual[key] == value, 'Incorrect '+key)
                else:
                    check(float(actual[key]), value)


def verify(directory, parent, weights=None):
    old, new = products(parent), products(directory)
    output = new['steps/curves', '']
    with np.load(old['steps/predict', '']/'forecasts.npz') as raw, np.load(
            new['steps/predict', '']/'forecasts.npz') as current:
        fields = dict(raw)
        require(set(fields) == set(current), 'Forecast inventory changed.')
        for key, value in fields.items():
            np.testing.assert_array_equal(value, current[key])
    summaries, fits, slopes = [], [], []
    arms = ['direct', 'jepa']
    count = 0
    with np.load(output/'errors.npz') as saved, np.load(old['steps/signals', '']/'errors.npz') as prior:
        np.testing.assert_array_equal(saved['ids'], np.arange(92_000_000, 92_000_064))
        np.testing.assert_array_equal(saved['arms'], arms)
        np.testing.assert_array_equal(saved['widths'], WIDTHS)
        np.testing.assert_array_equal(saved['routes'], list(product(range(2), repeat=3)))
        np.testing.assert_array_equal(prior['arms'], arms)
        np.testing.assert_array_equal(prior['ids'], saved['ids'])
        joint = list(prior['routes']).index('joint')
        for cohort, seeds in COHORTS.items():
            for data in (saved, fields, prior):
                np.testing.assert_array_equal(data[cohort], seeds)
            for degree in (3, 1):
                panels = []
                for seed in seeds:
                    pair = []
                    for arm in arms:
                        errors, (ordinary, sharp) = reconstruct(fields, f'/{cohort}/{seed}/{arm}/', degree)
                        slopes.append(dict(cohort=cohort, degree=degree, seed=seed, arm=arm,
                                           ordinary=ordinary, sharp=sharp))
                        pair.append(errors)
                    panels.append(pair)
                values = np.array(panels)
                check(saved[f'{cohort}/{degree}'], values)
                count += values.size
                for train, test, route in [('ordinary', 0, 0), ('ordinary', 1, 0), ('sharp', 1, 7)]:
                    check(values[:, :, test, route], prior[f'{cohort}/{train}/{WIDTHS[test]}/{degree}'][:, :, joint])
                for t, width in enumerate(WIDTHS):
                    for index, (a, b, w) in enumerate(product(WIDTHS, repeat=3)):
                        context = dict(cohort=cohort, degree=degree, test=width, target_curve=a, signal_curve=b, weight=w)
                        x, y = values[:, :, t, index].mean((2, 3)).T
                        gaps = x-y
                        for seed, left, right in zip(seeds, x, y, strict=True):
                            fits.append(dict(**context, seed=seed, direct=left, jepa=right, gap=left-right))
                        omitted = (sum(gaps)-gaps)/(len(gaps)-1)
                        summaries.append(dict(**context, direct=x.mean(), jepa=y.mean(), gap=x.mean()-y.mean(),
                                              positive=sum(gaps > 0), tied=sum(gaps == 0),
                                              omit_min=min(omitted), omit_max=max(omitted)))
    check_csv(output/'fits.csv', fits)
    check_csv(output/'summary.csv', summaries)
    if weights:
        with weights.open('x', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(slopes[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(slopes)
    print(f'Checked {count} errors, {len(fits)} fit rows and {len(summaries)} summaries.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('parent', type=Path)
    parser.add_argument('--weights', type=Path, help='write fitted slopes from the independent check')
    args = parser.parse_args()
    verify(args.directory, args.parent, args.weights)
