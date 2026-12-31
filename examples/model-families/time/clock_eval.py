"""Compare late actions on common handovers and whole trajectories."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

import clock_policy
from common import seed, write
import control


def handover(x, v):
    for _ in range(10):
        x, v, _ = control.transition(x, v, -(x+3*v).sign())
    return x, v


def rollout(net, signal, initial, first):
    x, v = initial
    actions, costs = [], []
    for step in range(first, control.HORIZON):
        state = clock_policy.observe(torch.stack([x, 5*v], 1), step, signal)
        a = net(state).argmax(1)-1
        x, v, cost = control.transition(x, v, a)
        actions.append(a)
        costs.append(cost)
    return torch.stack(actions, 1).numpy(), torch.stack(costs, 1).sum(1).tolist()


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        signal = cfg['signal']
        if subject != f"{signal}-s{cfg['seed']}" or benchmark != 'clock':
            raise ValueError('Check subject, saved settings and benchmark.')
        seed(cfg['seed'])
        net = clock_policy.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    initial = control.starts(512, torch.Generator().manual_seed(81629))
    mid = handover(*initial)
    arrays = dict(initial=torch.stack(initial, 1).numpy(), mid=torch.stack(mid, 1).numpy())
    values = []
    for key, channel, states, first in [('late', signal, mid, 10), ('total', signal, initial, 0),
                                        ('masked', 'constant', mid, 10)]:
        arrays[key], costs = rollout(net.eval(), channel, states, first)
        values.extend(dict(case=f'start-{i}', metric=key, value=c) for i, c in enumerate(costs))
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
