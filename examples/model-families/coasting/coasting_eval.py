"""Separate a controller's decision to coast from its choice of thrust direction."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from common import seed, write
import control
import timing

RULES = ('zero', 'late', 'gate', 'direction', 'veto', 'once')


def panel(number):
    x, v = control.starts(512, torch.Generator().manual_seed(number))
    for _ in range(10):
        x, v, _ = control.transition(x, v, -(x+3*v).sign())
    fresh = torch.stack([x, v], 1)
    return torch.cat([fresh, -fresh])


def decisions(net, x, v, tick):
    z = torch.full_like(x, tick)
    values = net(torch.stack([x, 5*v, z], 1))
    other = net(torch.stack([-x, -5*v, z], 1)).flip(1)
    left, coast, right = ((values+other)/2).unbind(1)
    toward = -torch.where(x != 0, x, v).sign().long()
    thrust = torch.where(left == right, toward, (right > left).long()*2-1)
    return coast >= torch.maximum(left, right), thrust


def intervene(rule, zero, late, used):
    coast, direction = zero
    wait, turn = late
    if rule == 'late':
        coast, direction = wait, turn
    elif rule == 'gate':
        coast = wait
    elif rule == 'direction':
        direction = turn
    elif rule == 'veto':
        coast = coast | wait
    elif rule == 'once':
        suppress = ~used & ~coast & wait & (direction != 0)
        used = used | suppress
        coast = coast | suppress
    elif rule != 'zero':
        raise ValueError('Unknown steering intervention.')
    return torch.where(coast, 0, direction), used


def rollout(net, states, rule):
    x, v = states.unbind(1)
    used = torch.zeros_like(x, dtype=torch.bool)
    actions, costs = [], []
    for _ in range(10):
        zero = decisions(net, x, v, 0.)
        late = decisions(net, x, v, -10/19)
        command, used = intervene(rule, zero, late, used)
        x, v, cost = control.transition(x, v, command)
        actions.append(command)
        costs.append(cost)
    actions = torch.stack(actions, 1)
    costs = torch.stack(costs, 1).sum(1).reshape(2, -1)
    if not torch.equal(actions[512:], -actions[:512]) or not torch.equal(costs[0], costs[1]):
        raise ValueError('The mirrored trajectories disagree.')
    return actions.to(torch.int8).numpy(), costs.mean(0).tolist()


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'coasting' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    fresh, old = panel(717194), panel(717193)
    arrays = dict(fresh=fresh.numpy(), old=old.numpy())
    values = []
    for key in RULES:
        arrays[key], costs = rollout(net, fresh, key)
        values.extend(dict(case=f'pair-{i}', metric=key, value=c) for i, c in enumerate(costs))
    for key in ('zero', 'late'):
        arrays['old_'+key], _ = rollout(net, old, key)
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
