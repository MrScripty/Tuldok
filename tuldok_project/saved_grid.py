"""Descriptive decomposition of a complete grid of paired, matched evaluations."""
from fractions import Fraction
from itertools import combinations
from math import prod

from . import saved_conditions, saved_switches


def _changes(factors, gaps):
    """Only compare cells that differ in one coordinate. Ties never reverse."""
    result = []
    for i, factor in enumerate(factors):
        pairs = reversals = 0
        for a, b in combinations(gaps, 2):
            if a[:i]+a[i+1:] == b[:i]+b[i+1:]:
                pairs += 1
                reversals += gaps[a] < 0 < gaps[b] or gaps[b] < 0 < gaps[a]
        result.append(dict(factor=factor, pairs=pairs, reversals=reversals))
    return result


def summarize(factors, gaps):
    """Split the variation of equally weighted cell gaps by orthogonal projection."""
    # At most 64 cell means. Exact ratios avoid squaring very small floats
    # to zero and subtracting large, nearly equal marginal sums in float.
    values = {cell: Fraction(gap) for cell, gap in gaps.items()}
    mean = sum(values.values()) / len(values)
    total = sum((v-mean)**2 for v in values.values())
    contrasts = [len(set(column))-1 for column in zip(*values, strict=True)]
    degrees = len(values)-1
    portions, components = {}, []
    for size in range(1, len(factors)+1):
        for axes in combinations(range(len(factors)), size):
            sums = {}
            for cell, value in values.items():
                key = tuple(cell[i] for i in axes)
                sums[key] = sums.get(key, 0) + value - mean
            count = len(values) // len(sums)
            # The projection on this subset contains all of its lower-order terms.
            subset = frozenset(axes)
            part = sum(s*s for s in sums.values()) / count - sum(v for k, v in portions.items() if k < subset)
            portions[subset] = part
            # Randomly reassigning the fixed gaps gives equal expected
            # variation per orthogonal contrast. This is a scale reference.
            df = prod(contrasts[i] for i in axes)
            components.append(dict(factors=[factors[i] for i in axes], degrees=df,
                                   share=float(part/total) if total else None,
                                   shuffled_mean=df/degrees if total else None))
    interactions = sum(v for k, v in portions.items() if len(k) > 1)
    interaction_df = degrees-sum(contrasts)
    return dict(mean=float(mean), degrees=degrees, components=components,
                interaction_share=float(interactions/total) if total else None,
                interaction_shuffled_mean=interaction_df/degrees if total else None,
                changes=_changes(factors, gaps))


def compare(project, root, benchmark, metric, *, arms, factors, average_over, arm_type,
            verify_inputs=False, expect_inventory=None):
    arms = saved_conditions.factor('arms', arms)
    if (not isinstance(factors, (tuple, list)) or not 2 <= len(factors) <= 4
            or any(not isinstance(k, str) or not k or k.strip() != k or not k.isprintable() for k in factors)
            or len(set([arms[0], *factors])) != len(factors)+1):
        raise ValueError('Choose two to four distinct integer settings apart from the arm.')
    with saved_conditions.study(project, root, benchmark, metric, arms, factors, arm_type,
                                verify_inputs=verify_inputs, expect_inventory=expect_inventory) as study:
        context, roster, read, doc = study
        levels = [sorted(set(axis)) for axis in zip(*roster, strict=True)]
        if any(len(axis) < 2 for axis in levels) or prod(map(len, levels)) != len(roster):
            raise ValueError('Export both arms at every combination of at least two levels per factor.')
        spec = saved_switches.average_spec(doc, average_over)
        cells = []
        gaps = {}
        for coordinates, _, info in saved_switches.paired_cells(roster, arms, read, context['cases'], spec):
            cells.append(dict(coordinates=list(coordinates), **info))
            gaps[coordinates] = info['gap']

    omissions = []
    for i, factor in enumerate(factors):
        for level in levels[i]:
            kept = {key: value for key, value in gaps.items() if key[i] != level}
            omissions.append(dict(factor=factor, omitted=level, **summarize(factors, kept)))
    return dict(format='tuldok_saved_grid_v1', **context, factors=list(factors), levels=levels, average_over=spec,
                cells=cells, summary=summarize(factors, gaps), omissions=omissions)
