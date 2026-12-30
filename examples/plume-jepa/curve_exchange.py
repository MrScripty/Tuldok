"""Which part of the local calibration changes the winner on the same test families?"""
from itertools import product
from pathlib import Path
import sys

import numpy as np

from pattern_scores import ARMS, gradient, write


WIDTHS = ('ordinary', 'sharp')
ROUTES = tuple(product(range(2), repeat=3))
PARTS = ('target_curve', 'signal_curve', 'weight')


def fit(density, signal, target, degree):
    if not (density.shape == signal.shape == target.shape and degree in (1, 3)):
        raise ValueError('Use matched fields and a linear or cubic curve.')
    x = np.polynomial.polynomial.polyvander(density.ravel(), degree)
    y = np.column_stack((target.ravel(), signal.ravel()))
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError('Calibration fields must be finite.')
    curves, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    error, extra = (y-x@curves).T
    if rank != degree+1 or np.linalg.norm(extra) <= 1e-12*np.linalg.norm(signal):
        raise ValueError('Calibration needs independent density terms and an additional signal.')
    return (*curves.T, (extra @ error)/(extra @ extra))


def apply(models, density, signal):
    a, b, w = zip(*models, strict=True)
    target = [np.polynomial.polynomial.polyval(density, coef) for coef in a]
    residual = [signal-np.polynomial.polynomial.polyval(density, coef) for coef in b]
    return np.stack([target[i]+w[k]*residual[j] for i, j, k in ROUTES])


def evaluate(fields, name, degree):
    models = []
    for width in WIDTHS:
        d, m = (fields[width+name+key][:32] for key in ('density', 'magnitude'))
        models.append(fit(d, m, gradient(fields[width][:32]), degree))
    scores = []
    for width in WIDTHS:
        d, m = (fields[width+name+key][32:] for key in ('density', 'magnitude'))
        expected = gradient(fields[width][32:])
        norm = np.linalg.norm(expected, axis=(-2, -1))
        forecasts = apply(models, d, m)
        if not np.all(norm > 0) or not np.isfinite(forecasts).all():
            raise ValueError('Need nonzero target fronts and finite predictions.')
        scores.append(np.linalg.norm(forecasts-expected, axis=(-2, -1))/norm)
    return np.stack(scores)


def analyse(path, output):
    with np.load(path) as raw:
        fields = dict(raw)
    np.testing.assert_array_equal(fields['ids'], np.r_[91_000_000:91_000_032, 92_000_000:92_000_064])
    saved = dict(ids=fields['ids'][32:], routes=ROUTES, arms=ARMS, widths=WIDTHS)
    fits, summaries = [], []
    for cohort, count in [('six', 6), ('twelve', 12)]:
        seeds = saved[cohort] = fields[cohort]
        if seeds.shape != (count,) or len(np.unique(seeds)) != count:
            raise ValueError('Incomplete or repeated seeds.')
        for degree in (3, 1):
            errors = np.array([[evaluate(fields, f'/{cohort}/{seed}/{arm}/', degree)
                                for arm in ARMS] for seed in seeds])
            if errors.shape != (count, 2, 2, 8, 64, 2) or not np.isfinite(errors).all():
                raise ValueError('Incomplete panel or invalid score.')
            saved[f'{cohort}/{degree}'] = errors
            means = errors.mean(-1).mean(-1)
            for t, width in enumerate(WIDTHS):
                for r, route in enumerate(ROUTES):
                    context = dict(cohort=cohort, degree=degree, test=width,
                                   **dict(zip(PARTS, [WIDTHS[k] for k in route], strict=True)))
                    direct, jepa = means[:, :, t, r].T
                    gaps = direct-jepa
                    for seed, a, b in zip(seeds, direct, jepa, strict=True):
                        fits.append(dict(**context, seed=seed, direct=a, jepa=b, gap=a-b))
                    omitted = [np.delete(gaps, i).mean() for i in range(count)]
                    summaries.append(dict(**context, direct=direct.mean(), jepa=jepa.mean(), gap=gaps.mean(),
                                          positive=int(sum(gaps > 0)), tied=int(sum(gaps == 0)),
                                          omit_min=min(omitted), omit_max=max(omitted)))
    write(output/'summary.csv', summaries)
    write(output/'fits.csv', fits)
    np.savez(output/'errors.npz', **saved)


if __name__ == '__main__':
    analyse(Path(sys.argv[1]), Path(sys.argv[2]))
