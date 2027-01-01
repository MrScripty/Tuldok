"""Explain the shift between two validation sets, using only pinned saved outputs."""
from hashlib import sha256
from itertools import combinations
import json
from math import fsum
from pathlib import Path
import sys

import numpy as np

from tuldok_project import v1


def read(root, pin, task, names, first):
    trace = v1.verify_saved_benchmark_inputs(root, task, expect=pin)
    rows = {r['run_id']: r for r in trace['products']}
    result = {}
    for run in trace['roots']:
        row = rows[run]
        fit = row['inputs']['{recipe}']['run_id']
        model = sha256((root/fit/'model.safetensors').read_bytes()).hexdigest()
        values = json.loads((root/run/'results.json').read_bytes())['values']
        by_case = {(v['metric'], v['case']): v['value'] for v in values}
        assert len(by_case) == len(values)
        near, reverse = np.array([[by_case[k, f'p{j}-{i}'] for j in range(first, first+4)
                                   for i in range(512)] for k in names])
        assert np.isfinite(near).all() and np.isfinite(reverse).all()
        result[row['subject']] = ((fit, model), near-reverse)
    assert len(result) == len(trace['roots']) == 24
    assert trace == v1.verify_saved_benchmark_inputs(root, task, expect=pin)
    return result


def explain(old, new):
    names = [f'timing-clock-{s}' for s in range(301, 325)]
    assert all(old[k][0] == new[k][0] for k in names)
    a, b = (np.stack([table[k][1] for k in names]) for table in (old, new))

    def summary(gaps):
        wins, losses = gaps[gaps > 0], -gaps[gaps < 0]
        count = np.sign(gaps).sum(1)
        totals = gaps.sum(1)
        return dict(wins=len(wins), losses=len(losses), mean_win=float(wins.mean()), mean_loss=float(losses.mean()),
                    mean=float(gaps.mean()), count_winners=int((count > 0).sum()),
                    disagree=int((count*totals < 0).sum()))

    before, after = summary(a), summary(b)
    # Change counts first, holding each sign's mean absolute cost at calibration.
    fixed_stakes = (after['wins']*before['mean_win']-after['losses']*before['mean_loss'])/a.size
    selected = np.where(a.sum(1) > 0)[0].tolist()
    assert len(selected) == 8
    # Independently enumerate via swaps, including the original assignment.
    others = sorted(set(range(len(names)))-set(selected))
    totals = [fsum(row) for row in b]
    counts = []
    for k in range(9):
        gains = [fsum(totals[i] for i in group) for group in combinations(others, k)]
        costs = [fsum(totals[i] for i in group) for group in combinations(selected, k)]
        counts.append(sum(g >= c for g in gains for c in costs))

    shifts = (b-a).mean(1)
    return dict(before=before, after=after, fresh_counts_old_stakes=fixed_stakes,
                as_good_by_swaps=counts, choice_gain_over_near=float(b[selected].sum()/a.size),
                by_fit={k: float(v) for k, v in zip(names, shifts, strict=True)})


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    gate, prior, choice, current = sys.argv[1:]
    result = explain(read(Path(gate), prior, 'gate', ['near_full', 'reverse_full'], 720401),
                     read(Path(choice), current, 'choice', ['near', 'reverse'], 720501))
    print(json.dumps(result, indent=2, allow_nan=False))
