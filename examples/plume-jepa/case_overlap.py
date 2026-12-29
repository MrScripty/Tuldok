"""W47. Match W23 plume readouts on the same seed, family and pair of futures."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


# W23 wrote one shared family axis for all methods in each verified panel.
PANELS = {
    'six': (5_000_000, (71, 83, 97, 109, 127, 139),
            '6db767fce6c3aae57f4153aace4d2e6a7b280ae4eb5b1f3912b2fc132ac9833f'),
    'twelve': (8_000_000, (203, 211, 223, 227, 233, 239, 251, 263, 269, 277, 281, 293),
               'c1fcf396009f2435dda4a96ce38a6449aedfa6d2f95990a604b225ef8e97af25'),
}
CONTRASTS = {
    'gradient_routes': ('magnitude', 'density'),
    'signed_probes': ('center', 'aligned'),
    'different_targets': ('magnitude', 'density_itself'),
}


def overlap(first, second):
    """Each input is JEPA minus direct error, paired fits by families."""
    if first.ndim != 2 or first.shape != second.shape or not first.size:
        raise ValueError('Expected two matching nonempty fit by family arrays')
    if not np.isfinite([first, second]).all():
        raise ValueError('Missing or invalid paired gap')
    a, b = first.mean(axis=0), second.mean(axis=0)
    joint = (first < 0) & (second > 0)
    votes = joint.sum(axis=0)
    majority = 2 * votes > len(first)
    reversal = (a < 0) & (b > 0)
    return {
        'jepa_then_direct': int(reversal.sum()),
        'direct_then_jepa': int(((a > 0) & (b < 0)).sum()),
        'both_jepa': int(((a < 0) & (b < 0)).sum()),
        'both_direct': int(((a > 0) & (b > 0)).sum()),
        'any_tie': int(((a == 0) | (b == 0)).sum()),
        'majority': int(majority.sum()),
        'unanimous': int((votes == len(first)).sum()),
        'both_checks': int((majority & reversal).sum()),
        'per_fit': joint.sum(axis=1).tolist(),
        'per_family': votes.tolist(),
        'first_gap': a.tolist(),
        'second_gap': b.tolist(),
    }


def panel(path, cohort):
    start, seeds, digest = PANELS[cohort]
    with path.open('rb') as source:
        if sha256(source.read()).hexdigest() != digest:
            raise ValueError(f'Expected the retained W23 {cohort} panel')
        source.seek(0)
        with np.load(source, allow_pickle=False) as archive:
            ids = archive['ids']
            np.testing.assert_array_equal(ids, np.arange(start, start + 64))
            report = dict(ids=ids.tolist(), seeds=seeds, sha256=digest)
            for width in ('ordinary', 'sharp'):
                gaps = {}
                for method in sorted(set().union(*CONTRASTS.values())):
                    arms = {}
                    for arm in ('direct', 'jepa'):
                        errors = np.stack([archive[f'{width}/{method}/{arm}-s{s}'] for s in seeds])
                        if errors.shape != (len(seeds), len(ids), 2):
                            raise ValueError('Expected two futures per fit and family')
                        arms[arm] = errors.mean(axis=2)
                    gaps[method] = arms['jepa'] - arms['direct']
                report[width] = {key: overlap(gaps[a], gaps[b]) for key, (a, b) in CONTRASTS.items()}
    return report


def analyse(directory):
    results = {}
    for cohort in PANELS:
        study = panel(directory / f'{cohort}-study.npz', cohort)
        if panel(directory / f'{cohort}-replay.npz', cohort) != study:
            raise ValueError('Inconsistent results on replay')
        results[cohort] = study
    results['typical'] = all(results[c]['sharp']['gradient_routes']['both_checks'] > 32
                             for c in PANELS)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    print(json.dumps(analyse(parser.parse_args().directory), allow_nan=False, indent=2))
