"""Measure the same final ten decisions and whole episodes on a fixed steering panel."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from common import seed, write
import control
import sources


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if subject != sources.name(cfg) or benchmark != 'sources':
            raise ValueError('Mismatch between policy and subject.')
        seed(cfg['seed'])
        net = sources.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    initial = control.starts(512, torch.Generator().manual_seed(81629))
    x, v = initial
    for _ in range(10):
        x, v, _ = control.transition(x, v, -(x+3*v).sign())
    mid = x, v
    arrays = dict(initial=torch.stack(initial, 1).numpy(), mid=torch.stack(mid, 1).numpy())
    values = []
    for key, states, first in [('late', mid, 10), ('total', initial, 0)]:
        x, v = states
        actions, costs = [], []
        for step in range(first, control.HORIZON):
            a = net(sources.observe(x, v, step, cfg['signal'])).argmax(1)-1
            x, v, cost = control.transition(x, v, a)
            actions.append(a)
            costs.append(cost)
        arrays[key] = torch.stack(actions, 1).numpy()
        scores = torch.stack(costs, 1).sum(1).tolist()
        values.extend(dict(case=f'start-{i}', metric=key, value=c) for i, c in enumerate(scores))
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
