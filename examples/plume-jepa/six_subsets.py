"""Count every six-pair subset on fixed panels. The subsets are dependent."""
import csv
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

ROUTES = ('magnitude', 'density')
WIDTHS = ('sharp', 'ordinary')
MEASURES = (*ROUTES, 'change', 'families')


def errors(result, subject, first):
    """Align both readouts for each family and future by identity, never file order."""
    if result['subject'] != subject or result['benchmark'] != 'test':
        raise ValueError('Wrong test subject')
    cells = np.full((2, 2, 64, 2), np.nan)
    ids = {f'scene-{first+i}': i for i in range(64)}
    for r in result['values']:
        if r['metric'] not in WIDTHS:
            continue  # W19 also exports its own change score.
        group = r['group']
        key = (WIDTHS.index(r['metric']), ROUTES.index(group['method']),
               ids[r['case']], ('continue', 'turn').index(group['future']))
        value = r['value']
        if not np.isnan(cells[key]) or type(value) not in (int, float) or not np.isfinite(value) or value < 0:
            raise ValueError('Duplicate or invalid error')
        cells[key] = value
    if np.isnan(cells).any():
        raise ValueError('Incomplete test panel')
    return cells.mean(axis=-1)


def compare(gaps):
    """Input axes are paired fit, width, route and family. Values are percentage points."""
    by_case = gaps.mean(axis=0)
    reversal = (by_case[:, 0] < 0) & (by_case[:, 1] > 0)
    rows = {}
    for width, (first, second), cases in zip(WIDTHS, by_case.mean(axis=-1), reversal, strict=True):
        rows[width] = dict(magnitude=float(first), density=float(second),
                           change=float(second-first), families=int(cases.sum()))
    return rows, reversal


def analyze(six, twelve):
    if len(six) != 6 or len(twelve) != 12 or six.keys() & twelve.keys():
        raise ValueError('Expected six and twelve distinct paired seeds')
    for data in (six, twelve):
        if any(type(seed) is not int or a.shape != (2, 2, 64) or not np.isfinite(a).all()
               for seed, a in data.items()):
            raise ValueError('Invalid paired panel')
    reference, _ = compare(np.stack(list(six.values())))
    full, _ = compare(np.stack(list(twelve.values())))
    counts = np.zeros((2, 64), dtype=int)
    rows = []
    for seeds in combinations(sorted(twelve), 6):
        scores, reversal = compare(np.stack([twelve[i] for i in seeds]))
        counts += reversal
        for width, score in scores.items():
            rows.append(dict(width=width, seeds=' '.join(map(str, seeds)), **score))
    panels = {}
    for width, tally in zip(WIDTHS, counts, strict=True):
        sample = [r for r in rows if r['width'] == width]
        summary = {}
        for name in MEASURES:
            values = [r[name] for r in sample]
            target = reference[width][name]
            summary[name] = dict(six=target, twelve=full[width][name], minimum=min(values),
                                 maximum=max(values), at_or_below=sum(x <= target for x in values))
        passed = sum(r['magnitude'] < 0 < r['density'] for r in sample)
        panels[width] = dict(reversals=passed, subsets=len(sample), measures=summary,
                             always=int((tally == len(sample)).sum()), never=int((tally == 0).sum()))
    return panels, rows, counts


def run(inputs, out):
    with np.load(inputs/'paired.npz') as data:
        sets = []
        for key, n in [('six', 6), ('twelve', 12)]:
            if data[key].shape != (n, 2, 2, 64):
                raise ValueError('Unexpected paired data shape')
            sets.append(dict(zip(data[key+'_seeds'].tolist(), data[key], strict=True)))
        first = int(data['first_twelve'])
    report, rows, counts = analyze(*sets)
    out.mkdir(exist_ok=True)
    (out/'report.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    with (out/'subsets.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (out/'families.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(('family', *WIDTHS))
        for i, values in enumerate(counts.T):
            writer.writerow((first+i, *values))


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
