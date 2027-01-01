"""Apply identical time inputs to all three policy families at evaluation."""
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


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if subject != f"timing-{cfg['signal']}-{cfg['seed']}" or benchmark != 'timing':
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    initial = control.starts(512, torch.Generator().manual_seed(92651))
    x, v = initial
    for _ in range(10):
        x, v, _ = control.transition(x, v, -(x+3*v).sign())
    mid = x, v
    arrays = dict(initial=torch.stack(initial, 1).numpy(), mid=torch.stack(mid, 1).numpy())
    values = []
    for key, sequence in dict(zero=[0.]*10, fixed=[-10/19]*10,
                              moving=[1-2*i/19 for i in range(10, 20)], total=[0.]*20).items():
        x, v = initial if key == 'total' else mid
        actions, costs = [], []
        for t in sequence:
            command = net(torch.stack((x, 5*v, torch.full_like(x, t)), dim=1)).argmax(1)-1
            x, v, cost = control.transition(x, v, command)
            actions.append(command)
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
