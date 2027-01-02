"""Plan a single optional coast using two synchronized simulated trajectories."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from common import seed
from control import transition
from margin_eval import drive, panel, timing

PANELS = range(721001, 721005)
METHODS = ('short', 'deep', 'complete')


def step(net, x, v, y, w):
    """Pack proposal, veto and post-coast proposal with their reflections."""
    z = torch.zeros_like(x)
    late = torch.full_like(x, -10/19)

    def pair(a, b, tick):
        return torch.stack((a, 5*b, tick), 1), torch.stack((-a, -5*b, tick), 1)

    queries = (*pair(x, v, z), *pair(x, v, late), *pair(y, w, z))
    a, b, c, d, e, f = net(torch.cat(queries)).chunk(6)

    def choose(direct, mirror, position, velocity):
        left, coast, right = ((direct+mirror.flip(1))/2).unbind(1)
        toward = -torch.where(position != 0, position, velocity).sign().long()
        thrust = torch.where(left == right, toward, (right > left).long()*2-1)
        return torch.where(coast >= torch.maximum(left, right), 0, thrust)

    left, coast, right = ((c+d.flip(1))/2).unbind(1)
    return choose(a, b, x, v), coast >= torch.maximum(left, right), choose(e, f, y, w)


def paths(net, states):
    x, v = y, w = states.unbind(1)
    offer = torch.full_like(x, 10, dtype=torch.long)
    used = torch.zeros_like(x, dtype=torch.bool)
    commands, costs = [], []
    for t in range(10):
        action, veto, alt = step(net, x, v, y, w)
        skip = ~used & veto & (action != 0)
        used |= skip
        keep = torch.where(skip, 0, action)
        go = transition(x, v, keep)
        saving = go[2] > transition(x, v, torch.zeros_like(action))[2]
        new = (offer == 10) & ~used & (keep != 0) & saving
        # Before the offer both paths follow the same policy, including its
        # late veto. Spending the offer disables any further veto on that path.
        spend = torch.where(new, 0, torch.where(offer == 10, keep, alt))
        offer[new] = t
        x, v, first = go
        y, w, second = transition(y, w, spend)
        commands.append(torch.stack((keep, spend)))
        costs.append(torch.stack((first, second)))
    return offer, torch.stack(commands, 2).to(torch.int8), torch.stack(costs, 2)


def decide(offer, commands, costs, horizon=10):
    gap = costs[0].double()-costs[1].double()
    if horizon < 10:
        gap = gap.masked_fill(torch.arange(10) >= offer[:, None]+horizon, 0)
    skip = gap.sum(1) > 0
    actions = torch.where(skip[:, None], commands[1], commands[0])
    paid = torch.where(skip[:, None], costs[1], costs[0])
    return dict(offer=offer, actions=actions, cost=paid.sum(1).double(), skip=skip)


def simulate(net, states, method, number):
    if method == 'complete':
        return decide(*paths(net, states))
    return drive(net, states, method, number)


def measure(net, states, number):
    data = {}
    pair = paths(net, states)
    data.update(zip(('offer', 'commands', 'costs'), pair))
    for method, depth in zip(METHODS, (2, 4, 10), strict=True):
        work = []
        with net.register_forward_pre_hook(lambda _, args: work.append(len(args[0]))):
            result = simulate(net, states, method, number)
        expected = decide(*pair, depth)
        for key in ('offer', 'actions', 'cost'):
            if not torch.equal(result[key], expected[key]):
                raise ValueError(f'{number} {method} differs on {key}')
        data[method] = result['cost']
        data[method+'_skip'] = expected['skip']
        data[method+'_work'] = torch.tensor(work)
    return data


def controller(path, subject):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if (cfg['signal'] != 'clock' or not 401 <= cfg['seed'] <= 424
                or subject != f"timing-clock-{cfg['seed']}"):
            raise ValueError('Expected the Steering demand controller.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    return net.eval()


def starts(number):
    states = panel(number)
    states[:, 1] *= 1.5
    return states.chunk(2)


@torch.inference_mode()
def score(path, subject, benchmark, out):
    if benchmark != 'fork':
        raise ValueError('Expected fork.')
    net = controller(path, subject)
    arrays, values = {}, []
    for number in PANELS:
        states, mirror = starts(number)
        data = measure(net, states, number)
        other = measure(net, mirror, number)
        prefix = f'{number}-'
        arrays[prefix+'states'] = states.numpy()
        for key, tensor in data.items():
            if not torch.equal(tensor, -other[key] if key == 'commands' else other[key]):
                raise ValueError(f'Reflection changed {key}.')
            arrays[prefix+key] = tensor.numpy()
        for method in METHODS:
            values.extend(dict(case=prefix+str(i), metric=method, value=value)
                          for i, value in enumerate(data[method].tolist()))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    with (out/'results.json').open('x') as target:
        json.dump(dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                       commit='', produced=date.today().isoformat(), values=values),
                  target, separators=(',', ':'), allow_nan=False)


if __name__ == '__main__':
    score(Path(sys.argv[1]), *sys.argv[2:4], Path(sys.argv[4]))
