"""Compare bounded controller predictions with an equal horizon of passive drift."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from coasting_eval import decisions, panel, rollout as ordinary
from common import seed, write
from control import transition
from lookahead_eval import proposal, rollout
import timing


def future(net, x, v, available, count, rule):
    remaining = torch.full_like(x, available, dtype=torch.bool)
    costs = []
    calls = 0
    for step in range(count):
        if rule == 'drift' and step > 0:
            action = torch.zeros_like(x, dtype=torch.long)
        else:
            action = proposal(net, x, v)
            calls += 2
            if available:
                veto, _ = decisions(net, x, v, -10/19)
                calls += 2
                skip = remaining & veto & (action != 0)
                remaining &= ~skip
                action = torch.where(skip, 0, action)
        x, v, cost = transition(x, v, action)
        costs.append(cost.double())
    return torch.stack(costs) if costs else x.new_empty((0, len(x)), dtype=torch.double), calls


def predict(net, states, rule):
    if rule not in ('feedback', 'drift'):
        raise ValueError('Unknown four-step policy.')
    x, v = states.unbind(1)
    first = torch.full_like(x, 10, dtype=torch.long)
    offer = first.clone()
    commands, costs = [], []
    calls = 0
    for t in range(10):
        action = proposal(net, x, v)
        veto, _ = decisions(net, x, v, -10/19)
        eligible = (first == 10) & (action != 0)
        skip = eligible & veto
        go = transition(x, v, action)
        coast = transition(x, v, torch.zeros_like(action))
        saving = go[2].double()-coast[2].double()
        new = eligible & ~veto & (offer == 10) & (saving > 0)
        if new.any():
            offer[new] = t
            count = min(3, 9-t)
            kept, a = future(net, *go[:2], True, count, rule)
            used, b = future(net, *coast[:2], False, count, rule)
            calls += a+b
            saving += (kept-used).sum(0)
            skip |= new & (saving > 0)
        first[skip] = t
        action = torch.where(skip, 0, action)
        x, v, cost = transition(x, v, action)
        commands.append(action)
        costs.append(cost)
    actions = torch.stack(commands, 1)
    total = torch.stack(costs, 1).sum(1)
    n = len(states)//2
    if (not torch.equal(actions[:n], -actions[n:]) or
            any(not torch.equal(a[:n], a[n:]) for a in (first, offer, total))):
        raise ValueError('The reflected trajectories disagree.')
    return dict(actions=actions.to(torch.int8).numpy(), first=first[:n].numpy(),
                offer=offer[:n].numpy(), cost=total[:n].numpy().astype(float), extra_calls=calls)


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if (benchmark != 'depth' or cfg['signal'] != 'clock' or cfg['seed'] not in range(301, 325)
                or subject != f"timing-clock-{cfg['seed']}"):
            raise ValueError('Expected a fresh countdown fit.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    arrays, values = {}, []
    for number in range(718301, 718305):
        states = panel(number)
        zero, base = ordinary(net, states, 'zero')
        runs = {k: rollout(net, states, k) for k in ('intact', 'cheap', 'lookahead')}
        runs.update({k: predict(net, states, k) for k in ('drift', 'feedback')})
        scores = {k: np.array(base)-r['cost'] for k, r in runs.items()}
        scores['ceiling'] = np.maximum(scores['intact'], scores.pop('cheap'))
        for key, run in runs.items():
            for field, value in run.items():
                arrays[f'{number}_{key}_{field}'] = value
        arrays[f'{number}_zero'] = zero
        arrays[f'{number}_states'] = states.numpy()
        values.extend(dict(case=f'p{number}-{i}', metric=k, value=float(v))
                      for k, row in scores.items() for i, v in enumerate(row))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
