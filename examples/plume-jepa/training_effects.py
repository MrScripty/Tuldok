"""Split the W61 fitted-cohort effect into training scenes and paired seed groups."""
import csv
from itertools import product
from pathlib import Path
import sys

import numpy as np

COHORTS = ('six', 'twelve')
ARMS = ('direct', 'jepa', 'radial', 'center')
METRICS = ('field', 'raw', 'components', 'density')
WIDTHS = ('ordinary', 'sharp')


def split(cube):
    """Axes are seed group, training families, calibration families and test families."""
    if cube.shape != (2, 2, 2, 2) or not np.isfinite(cube).all():
        raise ValueError('Expected all 16 responses.')
    # The fit switch is first or last twice each and in the middle twice.
    weights = np.array([[2, 1], [1, 2]]) / 6
    delta = np.sum(weights * (cube[1, 1] - cube[0, 0]))
    for axis, factor in enumerate(('seeds', 'scenes')):
        changes = np.diff(cube, axis=axis).reshape(2, 2, 2)
        effect = np.sum(changes.mean(0) * weights)
        yield dict(factor=factor, fits=delta, contribution=effect, smallest=changes.min(), largest=changes.max(),
                   dominant=bool(delta > 0 and effect > delta/2 and changes.min() > 0))


def paired(original, swapped, label):
    """Restore the same first and second training order in both seed groups."""
    for panel in (original, swapped):
        if tuple(panel['arms']) != ARMS or tuple(panel['metrics']) != METRICS:
            raise ValueError('Unrecognized arm or score order.')
    key = label+'_seeds'
    seeds = original[key]
    if (len(seeds) != (6 if label == 'six' else 12) or len(set(seeds)) != len(seeds)
            or not np.array_equal(seeds, swapped[key])):
        raise ValueError('Changed seed pairing.')
    panels = (original, swapped) if label == 'six' else (swapped, original)
    arrays = [panel[label] for panel in panels]
    if any(a.shape != (len(seeds), 4, 2, 2, 2, 4, 64, 2) or not np.isfinite(a).all() for a in arrays):
        raise ValueError('Incomplete panel scores.')
    return 100*np.stack(arrays, axis=1).mean(-1).mean(-1)


def analyze(source, exchange, output):
    output.mkdir(exist_ok=True)
    with np.load(source) as original, np.load(exchange) as swapped:
        scores = [paired(original, swapped, label) for label in COHORTS]
        seeds = [original[label+'_seeds'] for label in COHORTS]
    if set(seeds[0]).intersection(seeds[1]):
        raise ValueError('Overlapping seed groups.')
    cells, effects, omissions = [], [], []
    for w, m in product(range(2), range(4)):
        label = dict(width=WIDTHS[w], metric=METRICS[m])
        means = np.stack([group[..., w, m].mean(0) for group in scores])
        for f, d, c, t in product(range(2), repeat=4):
            cells.append(dict(**label, seeds=COHORTS[f], scenes=COHORTS[d], calibration=COHORTS[c],
                              test=COHORTS[t], **dict(zip(ARMS, means[f, d, :, c, t], strict=True))))
        for j in (0, 2, 3):
            gaps = [group[:, :, 1, :, :, w, m] - group[:, :, j, :, :, w, m] for group in scores]
            cube = np.stack([g.mean(0) for g in gaps])
            failed = dict(seeds=0, scenes=0)
            for f, group in enumerate(seeds):
                for i, seed in enumerate(group):
                    reduced = cube.copy()
                    reduced[f] = np.delete(gaps[f], i, axis=0).mean(0)
                    for row in split(reduced):
                        omissions.append(dict(**label, arm=ARMS[j], omitted=seed, **row))
                        failed[row['factor']] += int(not row['dominant'])
            for row in split(cube):
                effects.append(dict(**label, arm=ARMS[j], **row, failed_omissions=failed[row['factor']]))
    for name, rows in [('cells', cells), ('effects', effects), ('omissions', omissions)]:
        with (output/(name+'.csv')).open('x', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)


if __name__ == '__main__':
    analyze(*map(Path, sys.argv[1:]))
