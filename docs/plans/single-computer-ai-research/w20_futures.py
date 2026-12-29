"""Replay the W20 diagnostic on a trusted full plume readout replication export."""
import argparse
import json
from pathlib import Path

import numpy as np

from tuldok_project import saved_products

SEEDS = (203, 211, 223, 227, 233, 239, 251, 263, 269, 277, 281, 293)
FAMILIES = np.arange(8_000_000, 8_000_064)
FUTURES = ('continue', 'turn')
METHODS = ('magnitude', 'density')
WIDTHS = ('sharp', 'ordinary')


def errors(directory, subject, targets):
    """Check all six logged measurements per future against the actual fields."""
    result = json.loads((directory / 'results.json').read_bytes())
    if result['subject'] != subject or result['benchmark'] != 'test' or result['format'] != 'tuldok_results_v1':
        raise ValueError('Unexpected result identity.')
    logged = {}
    for row in result['values']:
        group = row['group']
        key = row['metric'], row['case'], group['future'], group['method']
        if key in logged or set(group) != {'future', 'method'}:
            raise ValueError(f'Duplicate or ambiguous observation {key}.')
        logged[key] = row['value']
    scores = {}
    with np.load(directory / 'fields.npz', allow_pickle=False) as fields:
        if not np.array_equal(fields['ids'], FAMILIES):
            raise ValueError('Expected the full replication panel in order.')
        for width in WIDTHS:
            truth = fields[width+'_truth']
            if truth.shape != (128, 24, 24) or not np.array_equal(truth, targets.setdefault(width, truth)):
                raise ValueError('Expected the same target fields for every fit.')
            norm = np.linalg.norm(truth, axis=(1, 2))
            if not (np.isfinite(norm) & (norm > 0)).all():
                raise ValueError('Invalid target norm.')
            estimates = {}
            for method in METHODS:
                prediction = fields[width+'_'+method]
                if prediction.shape != truth.shape or not np.isfinite(prediction).all():
                    raise ValueError('Invalid forecast.')
                estimates[method] = (np.linalg.norm(prediction-truth, axis=(1, 2)) / norm).reshape(-1, 2)
            estimates['change'] = estimates['density'] - estimates['magnitude']
            for method, values in estimates.items():
                metric = width + '_change' if method == 'change' else width
                for scene, pair in zip(FAMILIES, values, strict=True):
                    for future, estimate in zip(FUTURES, pair, strict=True):
                        key = metric, f'scene-{scene}', future, method
                        value = logged.pop(key, None)
                        if (type(value) not in (int, float) or not np.isfinite(value)
                                or not np.isfinite(estimate) or abs(value-estimate) > 1e-9):
                            raise ValueError(f'Missing or inconsistent score for {subject} {key}.')
            scores[width] = np.stack([estimates[k] for k in METHODS], axis=-1)
    if logged:
        raise ValueError('Unexpected observations.')
    return scores


def describe(values):
    """Summarize a seed by family matrix. Omissions retain all paired measurements."""
    def axis_summary(means):
        omitted = (means.sum() - means) / (len(means)-1)
        return dict(positive=int((means > 0).sum()), negative=int((means < 0).sum()),
                    omit_one_range=[float(omitted.min()), float(omitted.max())])

    return dict(mean=float(values.mean()), seed=axis_summary(values.mean(axis=1)),
                family=axis_summary(values.mean(axis=0)))


def summarize(gaps):
    # Axes are fit pair, scene, future, readout. Positive gaps favor direct training.
    change = gaps[..., 1] - gaps[..., 0]
    report = {}
    for i, future in enumerate(FUTURES):
        report[future] = {name: describe(gaps[:, :, i, j]) for j, name in enumerate(METHODS)}
        report[future]['change'] = describe(change[:, :, i])
    report['turn_minus_continue'] = describe(change[:, :, 1] - change[:, :, 0])
    report['paired_seed_gaps'] = gaps.mean(axis=1).reshape(len(SEEDS), 4).tolist()
    return report


def analyse(root):
    inventory = saved_products.verify(root)
    rows = {r['subject']: r for r in inventory['products'] if r['reference'] == 'benchmarks/test'}
    subjects = [f'{arm}-s{seed}' for seed in SEEDS for arm in ('direct', 'jepa')]
    if (set(rows) != set(subjects) or len({r['commit'] for r in rows.values()}) != 1
            or any(r['scratch'] or r['adopted'] for r in rows.values())):
        raise ValueError('Expected all paired evaluations from one committed build.')
    targets = {}
    scores = {name: errors(root / rows[name]['run_id'], name, targets) for name in subjects}
    if saved_products.verify(root) != inventory:
        raise ValueError('The saved copy changed during the analysis.')
    report = dict(seeds=SEEDS, families=len(FAMILIES), unit='percentage points',
                  columns=[f'{f}_{m}' for f in FUTURES for m in METHODS])
    for width in WIDTHS:
        pairs = [scores[f'jepa-s{s}'][width] - scores[f'direct-s{s}'][width] for s in SEEDS]
        report[width] = summarize(np.stack(pairs)*100)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyse(args.outputs), indent=2, allow_nan=False))
