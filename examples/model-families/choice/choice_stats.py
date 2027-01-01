"""Compare a frozen assignment with static choices and every equal-count alternative."""
from itertools import combinations
from math import comb, fsum
from statistics import mean, median


def rank(gaps, selected):
    # Scale binary floating-point totals to integers so ties count exactly.
    ratios = [v.as_integer_ratio() for v in gaps]
    scale = max(d for _, d in ratios)
    values = [n*(scale//d) for n, d in ratios]
    observed = sum(v for v, take in zip(values, selected, strict=True) if take)
    k = sum(selected)
    return dict(total=comb(len(values), k),
                as_good=sum(sum(c) >= observed for c in combinations(values, k)))


def decide(fits):
    if len(fits) != 24 or any(len(fit) != 4 for fit in fits):
        raise ValueError('Need all 24 controllers and four panels.')

    def trial(skip_fit=None, skip_panel=None):
        rows = [[p for j, p in enumerate(fit) if j != skip_panel]
                for i, fit in enumerate(fits) if i != skip_fit]

        def totals(field):
            return [fsum(p[field] for p in fit) for fit in rows]

        near, reverse, chosen = map(totals, ('near', 'reverse', 'chosen'))
        gaps = [a-b for a, b in zip(near, reverse)]
        n = 512*len(rows[0])
        extra = sum(totals('extra'))
        if extra <= 0:
            raise ValueError('Need positive extra deep work.')
        return dict(correct=sum(c == min(a, b) and a != b for a, b, c in zip(near, reverse, chosen)),
                    reverse_wins=sum(x > 0 for x in gaps), ties=gaps.count(0),
                    mean=mean(gaps)/n, median=median(gaps)/n,
                    over_near=(fsum(near)-fsum(chosen))/(n*len(rows)),
                    over_reverse=(fsum(reverse)-fsum(chosen))/(n*len(rows)),
                    share=sum(totals('rows'))/extra)

    all_fits = trial()
    without_fit = [trial(skip_fit=i) for i in range(24)]
    without_panel = [trial(skip_panel=j) for j in range(4)]
    adopt = (all_fits['correct'] >= 18 and all_fits['share'] <= .25
             and all(min(t['over_near'], t['over_reverse']) > 0 for t in [all_fits, *without_fit, *without_panel]))
    return dict(adopt=adopt, full=all_fits, omit_fit=without_fit, omit_panel=without_panel)
