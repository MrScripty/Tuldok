"""Hold the starts selected by a steering policy fixed and replace only the skip time."""
from collections import defaultdict
from datetime import date
import json
import math
from pathlib import Path
import sys

import numpy as np


def controls(actions, times, gains):
    rows, steps = actions.shape
    active = actions != 0
    selected = np.flatnonzero(times < steps)
    groups = defaultdict(list)
    for i in selected:
        groups[tuple(active[i])].append(i)
    permuted = np.zeros(rows)
    for indices in groups.values():
        # Under a uniform permutation every member is equally likely to supply the time.
        for i in indices:
            permuted[i] = math.fsum(gains[i, times[indices]])/len(indices)
    schedules = np.zeros((steps, rows))
    for target in range(steps):
        distances = np.abs(np.arange(steps)-target)
        nearest = np.where(active[selected], distances, steps).argmin(axis=1)
        schedules[target, selected] = gains[selected, nearest]
    best = max(schedules, key=math.fsum)
    return dict(first=schedules[0], last=schedules[-1], best=best, permuted=permuted)


def score(path, subject, benchmark, out):
    from safetensors import safe_open
    import torch

    from coasting_eval import panel
    from common import seed, write
    from feedback_eval import first_omission
    from lottery_eval import evaluate
    import timing

    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'schedule' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    with torch.inference_mode():
        original, paths = evaluate(net.eval(), panel(717197))
        zero, once = (torch.from_numpy(paths[k][:512]) for k in ('zero', 'once'))
        times = first_omission(zero, once).numpy()
        rows = controls(paths['zero'][:512], times, paths['gains'])
    rows.update(uniform=original['selected'], learned=original['learned'])
    values = [dict(case=f'pair-{i}', metric=key, value=float(v))
              for key, savings in rows.items() for i, v in enumerate(savings)]
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **paths)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
