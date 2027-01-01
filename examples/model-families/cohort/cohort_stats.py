"""Independent grouping and decision criteria for Steering cohort."""
from collections import Counter
from statistics import mean


def layout(first, name):
    if name == 'full':
        batches = [0]*len(first)
    elif name == 'blocks':
        batches = [i//128 for i in range(len(first))]
    elif name == 'deal':
        batches = [i % 4 for i in range(len(first))]
    else:
        raise ValueError('Unknown layout.')
    offers = list(zip(batches, first, strict=True))
    counts = Counter(offers)
    sizes = [counts[b, t] if t < 8 else 0 for b, t in offers]
    base_calls = 40*len(set(batches))+sum(t < 9 for b, t in counts)
    base_rows = 40*len(first)+6*sum(t < 9 for t in first)
    expected = {}
    for rule, threshold in [('short', len(first)+1), ('deep', 1), ('group', 4)]:
        extra = [(min(2, 8-t), n) for (_, t), n in counts.items() if n >= threshold and t < 8]
        calls = base_calls+sum(steps for steps, n in extra)
        rows = base_rows+6*sum(steps*n for steps, n in extra)
        expected[rule] = ([s >= threshold for s in sizes], [calls, rows])
    return sizes, expected


def decide(deep, group, avoided, additional, changed):
    if len(deep) != len(group) or len(deep) < 2:
        raise ValueError('Use matching gains from at least two fits.')
    ratios = []
    for skip in [None, *range(len(deep))]:
        full = mean(value for i, value in enumerate(deep) if i != skip)
        kept = mean(value for i, value in enumerate(group) if i != skip)
        ratios.append(kept/full if full > 0 else None)
    valid = None not in ratios
    return dict(retained=ratios[0], worst_omission=min(ratios[1:]) if valid else None,
                avoided_fraction=avoided/additional if additional > 0 else None,
                aggregate_pass=valid and min(ratios) >= .95 and additional > 0 and 10*avoided >= additional,
                invariant=changed == 0)
