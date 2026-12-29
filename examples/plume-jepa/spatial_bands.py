"""W54. Exchange donor fields before scoring the original readout routes."""
import json
from pathlib import Path
import sys

import numpy as np


ROUTES = ('learned', 'via_density', 'density')
WIDTHS = ('sharp', 'ordinary')


def broad(values):
    freq = np.rint(np.fft.fftfreq(24)*24)
    mask = freq[:, None]**2 + freq[None, :]**2 <= 36
    return np.fft.ifft2(np.fft.fft2(values)*mask).real


def gradient(values):
    return np.hypot(*[(np.roll(values, -1, axis)-np.roll(values, 1, axis))/2 for axis in (-2, -1)])


def cells(direct, jepa, truth, route, component='broad'):
    """Relative error by future, donors DD, DJ, JD, JJ in selected then remaining order."""
    if (route not in ROUTES or truth.ndim != 3 or truth.shape[1:] != (24, 24)
            or any(x.shape != truth.shape or not np.isfinite(x).all() for x in (direct, jepa, truth))):
        raise ValueError('Expected matched finite 24 × 24 fields.')
    transform = gradient if route == 'via_density' else np.asarray
    target = transform(truth)
    denominator = np.linalg.norm(target, axis=(-2, -1))
    if not np.all(denominator > 0):
        raise ValueError('Relative error requires nonzero target energy.')
    delta = jepa-direct
    mean = delta.mean(axis=(-2, -1), keepdims=True)
    if component == 'mean':
        change = mean
    elif component == 'pattern':
        change = broad(delta)-mean
    elif component == 'broad':
        change = broad(delta)
    else:
        raise ValueError('Unknown spatial component.')
    fields = (direct, jepa-change, direct+change, jepa)
    scores = np.stack([np.linalg.norm(transform(x)-target, axis=(-2, -1))/denominator for x in fields])
    if component == 'mean' and route == 'via_density':
        # A constant vanishes in a derivative. Check before treating roundoff as an exact tie.
        np.testing.assert_allclose(scores[[1, 2]], scores[[3, 0]], atol=1e-9, rtol=1e-9)
        scores[[1, 2]] = scores[[3, 0]]
    return scores


def contrasts(fits, route):
    """Keep donor direction fixed even if an individual pair reverses."""
    start, fine, coarse, end = (fits if route == 'learned' else fits[:, ::-1]).T
    gain = start-end
    result = dict(gain=float(gain.mean()), positive=int((gain > 0).sum()),
                  interaction=float((fine+coarse-start-end).mean()))
    for name, first, second in (('selected', start-coarse, fine-end), ('other', start-fine, coarse-end)):
        result[name+'_first'] = float(first.mean())
        result[name+'_second'] = float(second.mean())
        smaller = np.minimum(first, second)
        result[name+'_adverse'] = int((smaller < 0).sum())
        result[name+'_fits'] = int(((gain > 0) & (smaller > gain/2)).sum())
        result[name+'_pass'] = bool(gain.mean() > 0 and min(first.mean(), second.mean()) > gain.mean()/2)
    return result


def exchange(inputs, arrays, component):
    report = {}
    for cohort in ('six', 'twelve'):
        with np.load(inputs / (cohort+'.npz')) as saved:
            seeds = saved['seeds'].tolist()
            report[cohort] = dict(seeds=seeds)
            arrays[cohort+'/ids'] = saved['ids']
            arrays[cohort+'/seeds'] = saved['seeds']
            for width in WIDTHS:
                summary = report[cohort][width] = {}
                target = saved[width]
                for route in ROUTES:
                    name = 'magnitude' if route == 'learned' else 'density'
                    truth = gradient(target) if route == 'learned' else target
                    results = []
                    for seed in seeds:
                        key = f'{width}/{seed}/{name}/'
                        results.append(cells(saved[key+'direct'], saved[key+'jepa'], truth, route, component))
                    scores = np.stack(results).reshape(len(seeds), 4, 64, 2)
                    arrays[f'{component}/{cohort}/{width}/{route}'] = scores
                    fits = scores.mean(axis=-1).mean(axis=-1)
                    summary[route] = dict(contrasts(fits, route), dd_dj_jd_jj=fits.tolist())
    for band in ('selected', 'other'):
        report[band] = all(report[c]['sharp'][route][band+'_pass']
                           for c in ('six', 'twelve') for route in ('learned', 'via_density'))
    return report


def analyse(inputs, output):
    arrays = {}
    report = {key: exchange(inputs, arrays, key) for key in ('broad', 'mean', 'pattern')}
    output.mkdir(exist_ok=True)
    np.savez_compressed(output/'errors.npz', **arrays)
    (output/'report.json').write_text(json.dumps(report, allow_nan=False, indent=2)+'\n')


if __name__ == '__main__':
    analyse(Path(sys.argv[1]), Path(sys.argv[2]))
