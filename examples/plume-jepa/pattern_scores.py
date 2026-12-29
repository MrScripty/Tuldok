"""Exchange normalized broad patterns or their norms, leaving mean and fine structure intact."""
import csv
from pathlib import Path
import sys

import numpy as np


ARMS = ('direct', 'jepa')
ROUTES = ('learned', 'via_density', 'density')
MODES = ('raw', 'shape', 'strength', 'calibrated')
CONTRASTS = ('gap', 'shape_first', 'shape_last', 'strength_first', 'strength_last', 'remaining')


def pattern(field):
    k = np.rint(24*np.fft.fftfreq(24))
    radius = k[:, None]**2 + k**2
    return np.fft.ifft2(np.fft.fft2(field)*((radius > 0) & (radius <= 36))).real


def exchange(recipient, donor):
    if recipient.shape != donor.shape or recipient.shape[-2:] != (24, 24):
        raise ValueError('Use matched 24 × 24 forecasts.')
    own, other = pattern(recipient), pattern(donor)
    a, b = [np.linalg.norm(x, axis=(-1, -2), keepdims=True) for x in (own, other)]
    if not all(np.all(np.isfinite(x) & (x > 1e-12)) for x in (a, b)):
        raise ValueError('Both broad patterns need finite, nonzero energy.')
    rest = recipient-own
    return rest+other*(a/b), rest+own*(b/a)


def calibrate(field, truth):
    x = pattern(field[:32])
    y = pattern(truth[:32])
    energy = np.sum(x*x)
    if not (energy > 1e-12 and np.isfinite(energy) and np.isfinite(y).all()):
        raise ValueError('Cannot calibrate the broad pattern.')
    return max(0., float(np.sum(x*y)/energy))


def gradient(field):
    return np.hypot(*[(np.roll(field, 1, axis)-np.roll(field, -1, axis))/2 for axis in (-1, -2)])


def errors(field, donor, truth, route):
    scale = calibrate(field, truth)
    x = field[32:]
    variants = np.stack([x, *exchange(x, donor[32:]), x+(scale-1)*pattern(x)])
    target = truth[32:]
    if route == 'via_density':
        variants, target = gradient(variants), gradient(target)
    norm = np.linalg.norm(target, axis=(-2, -1))
    if not (np.all(norm > 0) and np.isfinite(norm).all() and np.isfinite(variants).all()):
        raise ValueError('Relative error requires finite fields and nonzero truth.')
    return np.linalg.norm(variants-target, axis=(-2, -1))/norm, scale


def gains(errors, route):
    loser, winner = (0, 1) if route == 'learned' else (1, 0)
    raw, shape, strength, calibrated = errors
    return (raw[loser]-raw[winner], raw[loser]-shape[loser], shape[winner]-raw[winner],
            raw[loser]-strength[loser], strength[winner]-raw[winner], calibrated[loser]-calibrated[winner])


def write(path, rows):
    with path.open('x', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def analyse(fields, output):
    fits, summary, saved = [], [], {}
    with np.load(fields) as data:
        np.testing.assert_array_equal(data['ids'], np.r_[91_000_000:91_000_032, 92_000_000:92_000_064])
        saved['ids'] = data['ids'][32:]
        for cohort, size in [('six', 6), ('twelve', 12)]:
            seeds = saved[cohort] = data[cohort]
            if len(seeds) != size or len(set(seeds)) != size:
                raise ValueError('Incomplete or repeated seed list.')
            for width in ('sharp', 'ordinary'):
                for route in ROUTES:
                    key = dict(cohort=cohort, width=width, route=route)
                    name = 'magnitude' if route == 'learned' else 'density'
                    target = gradient(data[width]) if route == 'learned' else data[width]
                    panels = []
                    for seed in seeds:
                        x, y = [data[f'{width}/{cohort}/{seed}/{arm}/{name}'] for arm in ARMS]
                        if not x.shape == y.shape == target.shape == (96, 2, 24, 24):
                            raise ValueError('Expected paired families on the full panel.')
                        d, sd = errors(x, y, target, route)
                        j, sj = errors(y, x, target, route)
                        paired = np.stack([d, j], axis=1)
                        panels.append(paired)
                        means = paired.mean(-1).mean(-1)
                        fits.append(dict(**key, seed=int(seed), direct_scale=sd, jepa_scale=sj,
                                         **dict(zip(CONTRASTS, gains(means, route), strict=True))))
                    saved[f'{cohort}/{width}/{route}'] = np.stack(panels)
                    values = np.stack(panels).mean(-1).mean(-1)
                    means = values.mean(0)
                    gap, first, last, a, b, remaining = gains(means, route)
                    pairs = np.array([gains(row, route) for row in values])
                    details = {m+'_'+arm: v for m, row in zip(MODES, means, strict=True)
                               for arm, v in zip(ARMS, row, strict=True)}
                    summary.append(dict(**key, **details, **dict(zip(CONTRASTS, gains(means, route), strict=True)),
                                        shape_pass=gap > 0 and min(first, last) > gap/2,
                                        strength_pass=gap > 0 and min(a, b) > gap/2,
                                        retained=gap > 0 and remaining >= gap/2,
                                        shape_positive=int(np.sum(pairs[:, 1:3].min(1) > 0)),
                                        strength_positive=int(np.sum(pairs[:, 3:5].min(1) > 0))))
    write(output/'summary.csv', summary)
    write(output/'fits.csv', fits)
    np.savez_compressed(output/'errors.npz', **saved)


if __name__ == '__main__':
    analyse(Path(sys.argv[1]), Path(sys.argv[2]))
