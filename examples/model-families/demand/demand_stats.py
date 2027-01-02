"""Fit-weighted comparison of an eight-controller choice with fixed and random rules."""
from itertools import combinations
from math import fsum


def compare(records, reverse, *, rank=False):
    """Each panel contains total costs for the same 512 starts."""
    n = len(records)
    selected = set(reverse) & records.keys()
    k = len(selected)
    # A gap is priority gain for reverse minus priority gain for near.
    gaps, chosen, near, opposite, gains = [], [], [], [], []
    for seed, panels in records.items():
        def total(metric):
            return fsum(p[metric] for p in panels)

        a, b = total('close_near'), total('close_reverse')
        x, y = total('order_near')-a, total('order_reverse')-b
        gaps.append(y-x)
        near.append(a)
        opposite.append(b)
        chosen.append(b if seed in selected else a)
        gains.append(y if seed in selected else x)
    observed = fsum(d for seed, d in zip(records, gaps) if seed in selected)
    excess = observed - k*fsum(gaps)/n
    scale = 1_000_000/(n*512*len(next(iter(records.values()))))
    result = dict(gain=scale*fsum(gains), uniform=scale*(fsum(gains)-excess),
                  excess=scale*excess, cost=scale*fsum(chosen),
                  vs_near=scale*(fsum(near)-fsum(chosen)),
                  vs_reverse=scale*(fsum(opposite)-fsum(chosen)))
    if rank:
        better = ties = 0
        for subset in combinations(gaps, k):
            diff = fsum(subset)-observed
            better += diff > 0
            ties += diff == 0
        result.update(better=better, ties=ties)
    return result


def summarize(records, reverse):
    full = compare(records, reverse, rank=True)
    checks = [full]
    for seed in records:
        checks.append(compare({s: p for s, p in records.items() if s != seed}, reverse))
    for i in range(4):
        checks.append(compare({s: p[:i]+p[i+1:] for s, p in records.items()}, reverse))
    ranges = {k: [min(c[k] for c in checks), max(c[k] for c in checks)]
              for k in ('excess', 'vs_near', 'vs_reverse')}
    return dict(full=full, ranges=ranges,
                predicts=ranges['excess'][0] > 0 and (full['better']+full['ties'])*10 <= 735471,
                prefer=min(ranges['vs_near'][0], ranges['vs_reverse'][0]) > 0)
