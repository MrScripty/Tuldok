"""Forecast the two steering paths with optional row selection and fused policy queries."""
import torch

METHODS = ('dense2', 'dense4', 'select4', 'pack2', 'pack4')
LATE = -10/19


def move(x, v, action):
    v = 0.90*v + 0.045*action
    x = x + v
    return x, v, x.square() + 0.4*v.square() + 0.002*action.square()


def inputs(x, v, tick):
    z = torch.full_like(x, tick)
    return torch.stack((x, 5*v, z), 1), torch.stack((-x, -5*v, z), 1)


def decide(x, v, values, reflected):
    left, coast, right = ((values+reflected.flip(1))/2).unbind(1)
    toward = -torch.where(x != 0, x, v).sign().long()
    thrust = torch.where(left == right, toward, (right > left).long()*2-1)
    return coast >= torch.maximum(left, right), thrust


def ask(net, x, v, tick):
    direct, mirror = inputs(x, v, tick)
    return decide(x, v, net(direct), net(mirror))


def future(net, keep, spend, count, packed):
    """Predict retaining the single veto versus consuming it now."""
    x, v = keep
    y, w = spend
    available = torch.ones_like(x, dtype=torch.bool)
    gain = torch.zeros_like(x, dtype=torch.float64)
    for _ in range(count):
        if packed:
            rows = (*inputs(x, v, 0.), *inputs(x, v, LATE), *inputs(y, w, 0.))
            a, b, c, d, e, f = net(torch.cat(rows)).chunk(6)
            wait, left = decide(x, v, a, b)
            veto, _ = decide(x, v, c, d)
            coast, right = decide(y, w, e, f)
        else:
            wait, left = ask(net, x, v, 0.)
            veto, _ = ask(net, x, v, LATE)
            coast, right = ask(net, y, w, 0.)
        skip = available & veto & ~wait & (left != 0)
        available &= ~skip
        x, v, cost = move(x, v, torch.where(wait | skip, 0, left))
        y, w, other = move(y, w, torch.where(coast, 0, right))
        gain += cost.double() - other.double()
    return gain


def drive(net, states, method):
    if method not in METHODS:
        raise ValueError('Unknown prediction method.')
    x, v = states.unbind(1)
    first = torch.full_like(x, 10, dtype=torch.long)
    offer = first.clone()
    commands, costs = [], []
    for t in range(10):
        wait, thrust = ask(net, x, v, 0.)
        veto, _ = ask(net, x, v, LATE)
        action = torch.where(wait, 0, thrust)
        eligible = (first == 10) & (action != 0)
        skip = eligible & veto
        go = move(x, v, action)
        coast = move(x, v, torch.zeros_like(action))
        gain = go[2].double() - coast[2].double()
        new = eligible & ~veto & (offer == 10) & (gain > 0)
        count = min(int(method[-1])-1, 9-t)
        if new.any():
            offer[new] = t
            if count and method.startswith('dense'):
                gain += future(net, go[:2], coast[:2], count, False)
            elif count:
                idx = new.nonzero().flatten()
                keep = go[0][idx], go[1][idx]
                spend = coast[0][idx], coast[1][idx]
                gain[idx] += future(net, keep, spend, count, method.startswith('pack'))
            skip |= new & (gain > 0)
        first[skip] = t
        action = torch.where(skip, 0, action)
        x, v, cost = move(x, v, action)
        commands.append(action)
        costs.append(cost)
    return dict(actions=torch.stack(commands, 1).to(torch.int8), offer=offer,
                first=first, cost=torch.stack(costs, 1).sum(1))
