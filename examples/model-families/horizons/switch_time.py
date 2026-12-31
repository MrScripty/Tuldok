"""Exploratory replay. Change one clock reading at a time with the other readings held fixed."""
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch
from torch import nn

from verify import read, scores


@torch.inference_mode()
def simulate(net, states, schedule):
    x, v = states.T.contiguous()
    commands, costs = [], []
    for step in schedule:
        time = torch.full_like(x, 1-2*step/19)
        action = net(torch.stack((x, 5*v, time), dim=1)).argmax(dim=1)-1
        v = .90*v + .045*action
        x = x + v
        commands.append(action)
        costs.append(x.square() + .4*v.square() + .002*action.square())
    return torch.stack(commands, 1).numpy(), torch.stack(costs, 1).sum(1).numpy()


def last_step(states, commands, alternative):
    """Keep the first nine decisions fixed and try all three possible final commands."""
    x, v = states.numpy().astype(float).T
    for action in commands[:, :-1].T:
        v = .9*v + .045*action
        x = x + v
    options = np.array([-1, 0, 1])
    speed = .9*v[:, None] + .045*options
    costs = (x[:, None]+speed)**2 + .4*speed**2 + .002*options**2
    regret = costs - costs.min(axis=1, keepdims=True)
    last = commands[:, -1]
    delta = regret[np.arange(len(last)), last+1] - regret[np.arange(len(last)), alternative+1]
    return np.stack([last, alternative, delta, regret[:, 1] < 1e-10], axis=1)


def differences(net, states, order, frozen, correct, reference):
    schedule = [14.5]*10
    previous, costs = simulate(net, states, schedule)
    np.testing.assert_array_equal(previous, frozen)
    np.testing.assert_array_equal(costs, reference['frozen'])
    changes = np.empty((10, 2))
    terminal = None
    for i in order:
        schedule[i] = 10+i
        current, updated = simulate(net, states, schedule)
        np.testing.assert_array_equal(current[:, :i], previous[:, :i])
        switched = current[:, i] != previous[:, i]
        np.testing.assert_array_equal(current[~switched], previous[~switched])
        if i == 9:
            terminal = last_step(states, current, previous[:, i])
        changes[i] = switched.mean(), (updated.astype(float)-costs).mean()
        previous, costs = current, updated
    np.testing.assert_array_equal(previous, correct)
    np.testing.assert_array_equal(costs, reference['late'])
    return changes, terminal


def analyze(path):
    torch.set_num_threads(1)
    net = nn.Sequential(nn.Linear(3, 24), nn.Tanh(), nn.Linear(24, 3)).eval()
    histories, endings = [], []
    for subject, (run, fit) in sorted(read(path, 'horizons').items()):
        if not subject.startswith('grid-clock-'):
            continue
        net.load_state_dict(load_file(path/fit/'model.safetensors', device='cpu'))
        reference = scores(path/run, subject, ('late', 'reverse', 'frozen', 'regret', 'flipped'))
        with np.load(path/run/'episodes.npz') as data:
            states = torch.from_numpy(data['mid'])
            forward, end = differences(net, states, range(10), data['frozen'], data['late'], reference)
            backward, _ = differences(net, states, reversed(range(10)), data['frozen'], data['late'], reference)
            histories.append([forward, backward])
            endings.append(end)
    if len(histories) != 64:
        raise ValueError('Need all 64 clock policies.')
    effects = np.array(histories)
    net_costs = effects[:, :, :, 1].sum(axis=2)
    np.testing.assert_allclose(net_costs[:, 0], net_costs[:, 1], rtol=0, atol=1e-12)
    real, frozen, delta, coast = np.concatenate(endings).T
    np.testing.assert_allclose(delta.mean(), effects[:, 0, -1, 1].mean(), rtol=0, atol=1e-8)
    switches = {}
    for key, mask in [('act', (real != 0) & (frozen == 0)), ('coast', (real == 0) & (frozen != 0)),
                      ('opposite', real*frozen < 0)]:
        switches[key] = dict(count=int(mask.sum()), coasting_optimal=int(coast[mask].sum()),
                             contribution=float(delta[mask].sum()/len(delta)))
    return dict(final_decision=switches, frozen_wins=int((net_costs[:, 0] > 0).sum()), total=float(net_costs[:, 0].mean()),
                by_decision=[dict(decision=11+i, forward_switch=float(a), forward_cost=float(b),
                                  backward_switch=float(c), backward_cost=float(d))
                             for i, ((a, b), (c, d)) in enumerate(zip(*effects.mean(axis=0)))])


if __name__ == '__main__':
    print(json.dumps(analyze(Path(sys.argv[1])), indent=2, allow_nan=False))
