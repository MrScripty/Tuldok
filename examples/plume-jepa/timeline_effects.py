"""Paired steering gains, using both student and teacher axes in each deletion."""
from itertools import product

import numpy as np

from command_access import SOURCES, TARGETS, VIEWS, WIDTHS, penalty


def crossing(steps, curves):
    """First sampled update clearing each curve's own threshold through the end."""
    curves = np.asarray(curves, dtype=float)
    if (curves.ndim != 2 or not len(curves) or curves.shape[1] != len(steps) or len(steps) < 2
            or steps[0] != 0 or np.any(np.diff(steps) <= 0) or not np.isfinite(curves).all()):
        raise ValueError('Expected a complete series for every seed omission.')
    if np.any(curves[:, -1] <= 0):
        return None
    misses = np.flatnonzero((curves < curves[:, -1:] / 2).any(axis=0))
    return int(steps[misses[-1]+1]) if len(misses) else int(steps[0])


def effects(scores, seeds, steps):
    """Compute gains in percentage points. The two-seed pilot has no viable omissions."""
    n = len(seeds)
    if (n < 2 or n != len(set(seeds)) or not np.isfinite(scores).all()
            or scores.shape != (len(VIEWS), n, n, len(steps), len(WIDTHS), len(TARGETS), len(SOURCES))):
        raise ValueError('Expected all scores on a complete grid of distinct seeds.')
    rows, decisions = [], []
    for a, w, t in product(range(len(VIEWS)), range(len(WIDTHS)), range(len(TARGETS))):
        series = scores[a, :, :, :, w, t]
        axes = dict(view=VIEWS[a], width=WIDTHS[w], target=TARGETS[t])
        curves = []
        for omit in ([None, *seeds] if n > 2 else [None]):
            keep = [i for i, seed in enumerate(seeds) if seed != omit]
            curve = []
            for k, step in enumerate(steps):
                grid = series[keep][:, keep, k]
                gain = grid[..., 2] - grid[..., 3]
                matched = float(gain.diagonal().mean())
                crossed = float(gain[~np.eye(len(keep), dtype=bool)].mean())
                gap = matched-crossed
                # Independently form the contrast from per-student error penalties.
                _, _, pooled, forecast = penalty(grid)
                np.testing.assert_allclose(gap, forecast-pooled, rtol=0, atol=1e-10)
                if step == 0 and abs(gap) > 1e-10:
                    raise ValueError('The initial forecast depends on the teacher.')
                rows.append(dict(**axes, omit=omit, step=step, matched=matched, crossed=crossed, gap=gap))
                curve.append(gap)
            curves.append(curve)
        if n > 2:
            first = crossing(steps, curves)
            decisions.append(dict(**axes, first=first, early=first is not None and first <= 128,
                                  final=curves[0][-1], final_min=min(c[-1] for c in curves[1:]),
                                  final_max=max(c[-1] for c in curves[1:])))
    return rows, decisions
