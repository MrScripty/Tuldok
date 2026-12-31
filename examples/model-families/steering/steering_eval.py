"""Compare a frozen policy with two controllers on identical initial states."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from common import seed, write
import control
from planner import advance, optimal, rounded


def replay(x, v, actions):
    total = 0.
    for action in actions:
        x, v, cost = advance(x, v, action)
        total += cost
    return x, v, total


def episode(x, v, policy):
    best, sequence = optimal(x, v, 20)
    baseline = rounded(x, v, 20)
    feedback = replay(x, v, baseline)[2]
    y, w, spent = replay(x, v, policy[:10])
    later = replay(y, w, policy[10:])[2]
    remaining, suffix = optimal(y, w, 10)
    early = spent+remaining-best
    late = later-remaining
    if min(early, late, feedback-best) < -1e-9:
        raise ValueError('A feasible trajectory beat the computed minimum.')
    row = dict(policy=spent+later, rounded=feedback, optimal=best, excess=spent+later-best,
               early=early, late=late, difference=spent+later-feedback)
    return row, sequence, baseline, suffix


@torch.inference_mode()
def score(path, subject, benchmark, out):
    n, panel = {'steering-original': (128, control.TEST_SEED), 'steering-repeat': (256, 51607)}[benchmark]
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if cfg['task'] != 'control' or subject != f"control-s{cfg['seed']}" or control.HORIZON != 20:
            raise ValueError('Check the policy, subject and horizon.')
        seed(cfg['seed'])
        net = control.model(cfg, None)
        net.load_state_dict({key: f.get_tensor(key) for key in f.keys()})
    starts = control.starts(n, torch.Generator().manual_seed(panel))
    actions, _ = control.rollout(net.eval(), starts)
    initial = torch.stack(starts, 1).numpy()
    values, best, feedback, suffix = [], [], [], []
    for i, ((x, v), policy) in enumerate(zip(initial.tolist(), actions.tolist(), strict=True)):
        row, sequence, baseline, tail = episode(x, v, policy)
        values.extend(dict(case=f'{benchmark}-{i}', metric=k, value=value) for k, value in row.items())
        best.append(sequence)
        feedback.append(baseline)
        suffix.append(tail)
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', initial=initial, policy=actions.numpy(), optimal=best, rounded=feedback, suffix=suffix)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='',
                                    produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
