"""Separate fit, calibration and test contributions over all orders of the panel exchanges."""
import csv
from itertools import permutations, product
from pathlib import Path
import sys

import numpy as np

COHORTS = ('six', 'twelve')
FACTORS = ('fits', 'calibration', 'test')


def decompose(cells):
    """Eight response means in percentage points, in fit, calibration and test order."""
    if cells.shape != (2, 2, 2) or not np.isfinite(cells).all():
        raise ValueError('Expected the complete two-by-two-by-two design.')
    shift = cells[1, 1, 1] - cells[0, 0, 0]
    margins = np.zeros(3)
    for order in permutations(range(3)):
        point = [0, 0, 0]
        for axis in order:
            before = cells[tuple(point)]
            point[axis] = 1
            margins[axis] += (cells[tuple(point)] - before)/6
    if not np.isclose(margins.sum(), shift, rtol=0, atol=1e-10):
        raise ValueError('Contributions do not recover the gap.')
    for axis, factor in enumerate(FACTORS):
        changes = np.diff(cells, axis=axis)
        yield dict(factor=factor, contrast=shift, contribution=margins[axis],
                   smallest=changes.min(), largest=changes.max(),
                   dominant=bool(shift > 0 and margins[axis] > shift/2 and changes.min() > 0))


def write(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def analyze(source, output):
    output.mkdir(exist_ok=True)
    cells, effects, omissions = [], [], []
    with np.load(source) as data:
        arms, metrics = data['arms'].tolist(), data['metrics'].tolist()
        # One paired response per fit after averaging its two futures and 64 families.
        means = [100*data[key].mean(-1).mean(-1) for key in COHORTS]
        seeds = [data[key+'_seeds'] for key in COHORTS]
    overall = np.stack([group.mean(0) for group in means])
    for w, width in enumerate(('ordinary', 'sharp')):
        for m, metric in enumerate(metrics):
            label = dict(width=width, metric=metric)
            for f, c, t in product(range(2), repeat=3):
                by_arm = dict(zip(arms, overall[f, :, c, t, w, m], strict=True))
                cells.append(dict(**label, fits=COHORTS[f], calibration=COHORTS[c], test=COHORTS[t], **by_arm))
            for arm in ('center', 'radial'):
                gaps = [group[:, arms.index('jepa'), :, :, w, m] - group[:, arms.index(arm), :, :, w, m]
                        for group in means]
                cube = np.stack([g.mean(0) for g in gaps])
                failures = {key: 0 for key in FACTORS}
                for f, cohort in enumerate(COHORTS):
                    for i, seed in enumerate(seeds[f]):
                        held = cube.copy()
                        held[f] = np.delete(gaps[f], i, axis=0).mean(0)
                        for result in decompose(held):
                            omissions.append(dict(**label, arm=arm, cohort=cohort, omitted=seed, **result))
                            failures[result['factor']] += int(not result['dominant'])
                for result in decompose(cube):
                    effects.append(dict(**label, arm=arm, **result, failed_omissions=failures[result['factor']]))
    write(output/'cells.csv', cells)
    write(output/'effects.csv', effects)
    write(output/'omissions.csv', omissions)


if __name__ == '__main__':
    analyze(*map(Path, sys.argv[1:]))
