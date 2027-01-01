"""Finite-horizon discrete control for the model-family steering environment."""
from functools import lru_cache


@lru_cache(maxsize=21)
def relaxed(n):
    """Continuous unconstrained value p*x² + 2*q*x*v + r*v² and feedback gains."""
    if n == 0:
        return 0., 0., 0., 0., 0.
    p, q, r, _, _ = relaxed(n-1)
    # Add the next-state cost, substitute x' = x + v', v' = .9*v + .045*u,
    # then minimize the resulting quadratic over real u.
    a = p + 1
    b = a + q
    c = a + 2*q + r + .4
    denom = .002 + .045**2*c
    gain_x, gain_v = .045*b/denom, .045*.9*c/denom
    return (a - denom*gain_x**2, .9*b - denom*gain_x*gain_v,
            .81*c - denom*gain_v**2, gain_x, gain_v)


def advance(x, v, action):
    v = .90*v + .045*action
    x += v
    return x, v, x*x + .4*v*v + .002*action*action


def rounded(x, v, n):
    """Nearest allowed first action with a continuous tail, recomputed every step."""
    actions = []
    for left in range(n, 0, -1):
        _, _, _, k, h = relaxed(left)
        action = max(-1, min(1, round(-k*x-h*v)))
        actions.append(action)
        x, v, _ = advance(x, v, action)
    return actions


def optimal(x, v, n, *, limit=1_000_000):
    """Return a minimizing discrete sequence or refuse an unfinished search."""
    if not 1 <= n <= 20:
        raise ValueError('Use one to twenty decisions.')
    best, path, visited = float('inf'), None, 0
    actions = [0]*n

    def search(x, v, elapsed, paid):
        nonlocal best, path, visited
        visited += 1
        if visited > limit:
            raise RuntimeError('Steering search exceeded the node budget.')
        if elapsed == n:
            if paid < best:
                best, path = paid, actions.copy()
            return
        p, q, r, _, _ = relaxed(n-elapsed-1)
        children = []
        for action in (-1, 0, 1):
            y, w, cost = advance(x, v, action)
            lower = paid + cost + p*y*y + 2*q*y*w + r*w*w
            children.append((lower, action, y, w, paid+cost))
        # Explore promising actions first. A small slack protects near ties.
        for lower, action, y, w, total in sorted(children):
            if lower > best+1e-12:
                break
            actions[elapsed] = action
            search(y, w, elapsed+1, total)

    search(x, v, 0, 0.)
    return best, path
