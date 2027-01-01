"""Separate gate choice, controller group and forecast replacement effects."""
from itertools import combinations
from math import comb, fsum, isfinite
from statistics import mean


def effects(a, b, c, d):
    return dict(rule=((a-b)+(c-d))/2, group=((a-c)+(b-d))/2,
                interaction=(a-b)-(c-d), gap=a-d)


def mechanism(a, rate_a, d, rate_d):
    if not rate_a or not rate_d:
        return None
    x, y = a/rate_a, d/rate_d
    return dict(frequency=(rate_a-rate_d)*(x+y)/2, value=(x-y)*(rate_a+rate_d)/2)


def dominant(checks):
    for x, y in (('rule', 'group'), ('group', 'rule')):
        if checks and all(e[x] > abs(e[y]) for e in checks):
            return x
    return None


def assignments(near, reverse, chosen):
    """Exact ranks using a shared power-of-two denominator for binary floats."""
    n, k = len(chosen), sum(chosen)
    if not 0 < k < n or not all(map(isfinite, near+reverse)):
        raise ValueError('Need both groups and finite gains.')
    ratios = [x.as_integer_ratio() for x in near+reverse]
    scale = max(d for _, d in ratios)
    values = [v*(scale//d) for v, d in ratios]
    pairs = list(zip(values[:len(near)], values[len(near):], chosen, strict=True))
    base = sum(near_value for near_value, _, _ in pairs)
    deltas = [r-u for u, r, _ in pairs]
    actual = sum(r-u for u, r, use in pairs if use)
    below = above = 0
    for selection in combinations(deltas, k):
        gap = sum(selection)
        below += gap < actual
        above += gap > actual
    return dict(below=below, above=above, equal=comb(n, k)-below-above,
                assigned=(base+actual)/(scale*n), mean=(base*n+sum(deltas)*k)/(scale*n*n))


def summarize(records):
    if set(records) != set(range(301, 325)) or any(len(r['panels']) != 4 for r in records.values()):
        raise ValueError('Expected 24 fits and four panels each.')
    rows = [records[i] for i in sorted(records)]
    labels = [r['gate'] for r in rows]
    if labels.count('reverse') != 8 or labels.count('near') != 16:
        raise ValueError('Missing original assignment.')

    def cell(group, gate, omit_fit=None, omit_panel=None):
        data = [p[gate] for i, row in enumerate(rows) if labels[i] == group and i != omit_fit
                for j, p in enumerate(row['panels']) if j != omit_panel]
        count = sum(p['slots'] for p in data)
        saving = fsum(p['gain'] for p in data)
        return dict(gain=saving/(512*len(data)), slots=count, rate=count/(512*len(data)),
                    per_slot=saving/count if count else None)

    def cells(**omit):
        return [cell(g, h, **omit) for g in ('reverse', 'near') for h in ('reverse', 'near')]

    def split(values):
        return effects(*(v['gain'] for v in values))

    def gains(gate):
        return [mean(p[gate]['gain'] for p in row['panels'])/512 for row in rows]

    full = cells()
    a, _, _, d = full
    checks = [split(full)]+[split(cells(omit_fit=i)) for i in range(24)]
    checks += [split(cells(omit_panel=j)) for j in range(4)]
    bounds = {key: [min(c[key] for c in checks), max(c[key] for c in checks)] for key in checks[0]}
    return dict(cells=dict(zip('ABCD', full)), effects=checks[0], sensitivities=bounds,
                dominant=dominant(checks), replacements=mechanism(a['gain'], a['rate'], d['gain'], d['rate']),
                assignments=assignments(gains('near'), gains('reverse'), [g == 'reverse' for g in labels]))
