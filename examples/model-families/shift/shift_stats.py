"""Pair the number of requests and assess near minus reverse trip costs."""
from math import fsum
from statistics import mean


def match(near, reverse):
    shared, left, right = [], [], []
    for i, (a, b) in enumerate(zip(near, reverse, strict=True)):
        if a and b:
            shared.append(i)
        elif a:
            left.append(i)
        elif b:
            right.append(i)
    cap = min(len(left), len(right))
    return sorted(shared+left[:cap]), sorted(shared+right[:cap])


def expected(costs, k):
    """Expected total contribution when keeping k of n requests uniformly."""
    if not 0 <= k <= len(costs):
        raise ValueError('Impossible number of requests.')
    return fsum(costs)*(k/len(costs)) if k else 0.


def decide(gaps, labels):
    if (len(gaps) != 24 or any(len(row) != 4 for row in gaps)
            or len(labels) != 24 or set(labels) != {'near', 'reverse'}):
        raise ValueError('Require 24 controller choices and four paired panels.')

    def trial(skip=None, drop=None):
        values = [(mean(x for j, x in enumerate(row) if j != drop), rule == 'reverse')
                  for i, (row, rule) in enumerate(zip(gaps, labels)) if i != skip]
        return dict(correct=sum(x > 0 if reverse else x < 0 for x, reverse in values),
                    ties=sum(x == 0 for x, _ in values),
                    over_near=mean(x if reverse else 0. for x, reverse in values),
                    over_reverse=mean(0. if reverse else -x for x, reverse in values))

    full = trial()
    omit_fit = [trial(skip=i) for i in range(24)]
    omit_panel = [trial(drop=i) for i in range(4)]
    worst = {k: min(t[k] for t in [full, *omit_fit, *omit_panel]) for k in ('over_near', 'over_reverse')}
    return dict(full=full, minimum=worst, omit_panel=omit_panel,
                passed=full['correct'] >= 18 and min(worst.values()) > 0)
