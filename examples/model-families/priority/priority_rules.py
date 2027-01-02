"""Choose who receives the existing quota for a single controller and tick."""
from math import isfinite

PRIORITIES = ('order', 'close', 'far')
GATES = ('near', 'reverse')
POLICIES = tuple(p+'_'+g for p in PRIORITIES for g in GATES)


def schedule(gaps, policy):
    if policy not in POLICIES or not all(map(isfinite, gaps)):
        raise ValueError('Expected finite two-command gaps and a known priority rule.')
    priority, gate = policy.split('_')
    # Common requests are compulsory. Both exclusive groups keep
    # the same number, so all six policies do the same model work.
    common = [i for i, g in enumerate(gaps) if -.00075 <= g <= 0]
    near = [i for i, g in enumerate(gaps) if 0 < g <= .00075]
    reverse = [i for i, g in enumerate(gaps) if g < -.00075]
    keep = min(len(near), len(reverse))
    requests = near if gate == 'near' else reverse
    if priority != 'order':
        requests.sort(key=lambda i: abs(gaps[i]), reverse=priority == 'far')
    return sorted(common+requests[:keep])
