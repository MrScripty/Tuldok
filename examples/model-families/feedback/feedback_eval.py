"""Hold later commands fixed to measure the effect of feedback after coasting."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from coasting_eval import decisions, panel, rollout
from common import seed, write
import control
import timing

DELAYS = {'delay1': 1, 'delay3': 3, 'frozen': 10}


def first_omission(zero, once):
    changed = zero != once
    first = changed & (changed.int().cumsum(1) == 1)
    if ((zero[first] == 0) | (once[first] != 0)).any():
        raise ValueError('The first change must suppress thrust.')
    return torch.where(changed.any(1), first.int().argmax(1), zero.shape[1])


def delayed(net, states, zero, first, delay):
    x, v = states.unbind(1)
    actions, costs = [], []
    for t, planned in enumerate(zero.T):
        # A held action is the original command, even if the vehicle has moved.
        action = torch.where(first == t, 0, planned)
        if t > delay:
            wait, thrust = decisions(net, x, v, 0.)
            feedback = torch.where(wait, 0, thrust)
            action = torch.where(t > first + delay, feedback, action)
        x, v, cost = control.transition(x, v, action)
        actions.append(action)
        costs.append(cost)
    commands = torch.stack(actions, 1)
    totals = torch.stack(costs, 1).sum(1).reshape(2, -1)
    half = len(states)//2
    if not torch.equal(commands[half:], -commands[:half]) or not torch.equal(totals[0], totals[1]):
        raise ValueError('Mirrored episodes disagree.')
    return commands.to(torch.int8).numpy(), totals.mean(0).tolist()


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'feedback' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    states = panel(717195)
    arrays, totals = dict(states=states.numpy()), {}
    for rule in ('zero', 'once'):
        arrays[rule], totals[rule] = rollout(net, states, rule)
    zero = torch.from_numpy(arrays['zero']).long()
    first = first_omission(zero, torch.from_numpy(arrays['once']))
    for rule, delay in DELAYS.items():
        arrays[rule], totals[rule] = delayed(net, states, zero, first, delay)
    values = [dict(case=f'pair-{i}', metric=rule, value=cost)
              for rule, costs in totals.items() for i, cost in enumerate(costs)]
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
