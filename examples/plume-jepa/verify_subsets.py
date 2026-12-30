"""Recompute W70 from the saved prediction fields, without the analysis code or stored scores."""
import argparse
import csv
from itertools import combinations
import json
from pathlib import Path

import numpy as np

from case_overlap import PANELS
from tuldok_project import saved_products


def fields(directory, cohort, width):
    first, seeds, _ = PANELS[cohort]
    record = saved_products.verify(directory)
    paths = {r['subject']: directory/r['run_id'] for r in record['products'] if r['reference'] == 'benchmarks/test'}
    reference = None
    pairs = []
    for seed in seeds:
        arms = []
        for arm in ('direct', 'jepa'):
            with np.load(paths[f'{arm}-s{seed}']/'fields.npz') as f:
                np.testing.assert_array_equal(f['ids'], np.arange(first, first+64))
                y = f[width+'_truth']
                if reference is None:
                    reference = y
                np.testing.assert_array_equal(y, reference)
                predictions = np.stack([f[width+'_magnitude'], f[width+'_density']])
                errors = np.linalg.norm(predictions-y, axis=(-2, -1))/np.linalg.norm(y, axis=(-2, -1))
                if errors.shape != (2, 128) or not np.isfinite(errors).all():
                    raise ValueError('Invalid test prediction')
                arms.append(errors.reshape(2, 64, 2))
        pairs.append(arms[1]-arms[0])
    return 100*np.stack(pairs).mean(axis=-1)


def check(first, second, export):
    runs = saved_products.verify(export)['products']
    if len(runs) != 1 or runs[0]['reference'] != 'steps/subsets':
        raise ValueError('Expected a single subsets analysis')
    root = export/runs[0]['run_id']
    with (root/'subsets.csv').open() as f:
        data = list(csv.DictReader(f))
    with (root/'families.csv').open() as f:
        families = list(csv.DictReader(f))
    reports = json.loads((root/'report.json').read_bytes())
    seeds = PANELS['twelve'][1]
    choices = list(combinations(range(12), 6))
    matrix = np.zeros((924, 12))
    for i, choice in enumerate(choices):
        matrix[i, list(choice)] = 1/6
    np.testing.assert_allclose(matrix + matrix[::-1], 1/6)
    np.testing.assert_equal(len(data), 1848)
    np.testing.assert_array_equal([int(r['family']) for r in families], np.arange(8_000_000, 8_000_064))
    for width in ('sharp', 'ordinary'):
        original = fields(first, 'six', width)
        replication = fields(second, 'twelve', width)
        by_case = (matrix @ replication.reshape(12, -1)).reshape(924, 2, 64)
        np.testing.assert_allclose((by_case+by_case[::-1])/2 - replication.mean(axis=0), 0, atol=1e-9)
        panels = np.concatenate([by_case, original.mean(axis=0, keepdims=True),
                                 replication.mean(axis=0, keepdims=True)])
        learned, derived = panels.mean(axis=-1).T
        wins = (panels[:, 0] < 0) & (panels[:, 1] > 0)
        tally = wins[:-2].sum(axis=0)
        np.testing.assert_array_equal([int(r[width]) for r in families], tally)
        rows = [r for r in data if r['width'] == width]
        expected = [tuple(seeds[i] for i in c) for c in choices]
        if [tuple(map(int, r['seeds'].split())) for r in rows] != expected:
            raise ValueError('Subset identities differ')
        report = reports[width]
        for name, values in [('magnitude', learned), ('density', derived),
                             ('change', derived-learned), ('families', wins.sum(axis=1))]:
            subset, six, twelve = values[:-2], values[-2], values[-1]
            np.testing.assert_allclose([float(r[name]) for r in rows], subset, atol=1e-9, rtol=0)
            stats = report['measures'][name]
            np.testing.assert_allclose([stats[k] for k in ('six', 'twelve', 'minimum', 'maximum', 'at_or_below')],
                                       [six, twelve, subset.min(), subset.max(), (subset <= six).sum()],
                                       atol=1e-9, rtol=0)
        np.testing.assert_array_equal([report[k] for k in ('reversals', 'subsets', 'always', 'never')],
                                      [((learned[:-2] < 0) & (derived[:-2] > 0)).sum(), 924,
                                       (tally == 924).sum(), (tally == 0).sum()])
    return runs[0]['run_id'], [(root/name).read_bytes() for name in ('subsets.csv', 'families.csv', 'report.json')]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('six', 'twelve', 'export'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print('Verified', check(args.six, args.twelve, args.export)[0])
