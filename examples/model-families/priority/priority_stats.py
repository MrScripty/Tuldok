"""Allocation bounds and paired sensitivity on 24 controllers and four panels."""
from math import fsum, isfinite
from statistics import mean


def bounds(values, count):
    """Expected and largest sums when selecting exactly count elements."""
    if not 0 <= count <= len(values) or not all(map(isfinite, values)):
        raise ValueError('Expected a feasible quota and finite contributions.')
    if not count:
        return 0., 0.
    return fsum(values)*(count/len(values)), fsum(sorted(values, reverse=True)[:count])


def margins(rows):
    if len(rows) != 24 or any(len(row) != 4 or not all(map(isfinite, row)) for row in rows):
        raise ValueError('Require every fit and panel.')
    by_fit = list(map(mean, rows))
    base = mean(by_fit)
    fits = [mean(by_fit[:i]+by_fit[i+1:]) for i in range(24)]
    panels = [mean(mean(r[:j]+r[j+1:]) for r in rows) for j in range(4)]
    return dict(mean=base, better=sum(x > 0 for x in by_fit), tied=by_fit.count(0),
                omit_fit=[min(fits), max(fits)], omit_panel=panels,
                passed=min(base, *fits, *panels) > 0)


def verdict(rows, labels):
    if len(labels) != 24 or labels.count('reverse') != 8 or labels.count('near') != 16:
        raise ValueError('The original assignment is required.')
    near = margins([row if label == 'reverse' else [0.]*4 for row, label in zip(rows, labels, strict=True)])
    reverse = margins([[-x for x in row] if label == 'near' else [0.]*4 for row, label in zip(rows, labels)])
    gaps = list(map(mean, rows))
    correct = sum(x > 0 if label == 'reverse' else x < 0 for x, label in zip(gaps, labels))
    return dict(correct=correct, ties=gaps.count(0.), over_near=near, over_reverse=reverse,
                passed=correct >= 18 and near['passed'] and reverse['passed'])
