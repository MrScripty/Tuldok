"""Change only the clock input of a trained steering policy."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from common import seed, write
import control
import planner
import sources


def first_cost(x, v, action, left):
    y, w, cost = planner.advance(x, v, action)
    return cost if left == 1 else cost + planner.optimal(y, w, left-1)[0]


def probe(net, signal, x, v, arrays):
    # Reversal maps the four equally weighted horizons onto one another.
    horizons = (1, 4, 7, 10)
    choices = np.stack([net(sources.observe(x, v, 20-n, signal)).argmax(1).numpy() for n in horizons])
    states = list(zip(x.tolist(), v.tolist()))
    costs = np.array([[[first_cost(p, w, a, n) for a in (-1, 0, 1)] for p, w in states]
                      for n in horizons])
    regret = costs - costs.min(axis=2, keepdims=True)
    arrays.update(choices=choices-1, costs=costs)

    def measure(indices):
        return np.take_along_axis(regret, indices[:, :, None], axis=2).mean(axis=0).ravel()

    return dict(regret=measure(choices), flipped=measure(choices[::-1]))


def rollout(net, signal, x, v, steps):
    actions, costs = [], []
    for t in steps:
        a = net(sources.observe(x, v, t, signal)).argmax(1)-1
        x, v, cost = control.transition(x, v, a)
        actions.append(a)
        costs.append(cost)
    return torch.stack(actions, 1).numpy(), torch.stack(costs, 1).sum(1).numpy()


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if subject != sources.name(cfg) or benchmark != 'horizons':
            raise ValueError('Mismatch between policy and subject.')
        seed(cfg['seed'])
        net = sources.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    x, v = control.starts(512, torch.Generator().manual_seed(81629))
    for _ in range(10):
        x, v, _ = control.transition(x, v, -(x+3*v).sign())
    arrays = dict(mid=torch.stack([x, v], 1).numpy())
    scores = probe(net, cfg['signal'], x, v, arrays)
    for key, steps in dict(late=range(10, 20), reverse=range(19, 9, -1), frozen=[14.5]*10).items():
        arrays[key], scores[key] = rollout(net, cfg['signal'], x, v, steps)
    values = [dict(case=f'start-{i}', metric=key, value=float(c))
              for key, rows in scores.items() for i, c in enumerate(rows)]
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
