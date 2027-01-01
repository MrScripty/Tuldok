"""Decide once whether to coast, with or without predicting the following command."""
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
import timing


def proposal(net, x, v):
    wait, thrust = decisions(net, x, v, 0.)
    return torch.where(wait, 0, thrust)


def next_cost(net, x, v, available):
    action = proposal(net, x, v)
    if available:
        veto, _ = decisions(net, x, v, -10/19)
        action = torch.where(veto, 0, action)
    return transition(x, v, action)[2]


def rollout(net, states, rule):
    if rule not in ('intact', 'cheap', 'lookahead'):
        raise ValueError('Unknown coast rule.')
    x, v = states.unbind(1)
    first = torch.full_like(x, 10, dtype=torch.long)
    offer = first.clone()
    commands, costs = [], []
    extra_calls = 0
    for t in range(10):
        action = proposal(net, x, v)
        veto, _ = decisions(net, x, v, -10/19)
        eligible = (first == 10) & (action != 0)
        skip = eligible & veto
        if rule != 'intact':
            go = transition(x, v, action)
            coast = transition(x, v, torch.zeros_like(action))
            saving = go[2].double()-coast[2].double()
            new = eligible & ~veto & (offer == 10) & (saving > 0)
            offer[new] = t
            if rule == 'lookahead' and t < 9 and new.any():
                # Keep batch geometry fixed. Each decision evaluates both reflections.
                saving += next_cost(net, *go[:2], True).double()-next_cost(net, *coast[:2], False).double()
                extra_calls += 6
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
    return dict(actions=actions.to(torch.int8).numpy(), first=first[:n].numpy(), offer=offer[:n].numpy(),
                cost=total[:n].numpy().astype(float), extra_calls=extra_calls)


def matched(base, cheap, offered, accepted):
    count = np.count_nonzero(offered)
    if not 0 <= accepted <= count or np.any(base[~offered] != cheap[~offered]):
        raise ValueError('Check the extra coast opportunities.')
    return base+(accepted/count if count else 0.)*(cheap-base)


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'lookahead' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected benchmark or subject.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    arrays, values = {}, []
    for number in range(717201, 717205):
        states = panel(number)
        zero, base = ordinary(net, states, 'zero')
        runs = {k: rollout(net, states, k) for k in ('intact', 'cheap', 'lookahead')}
        scores = {k: np.array(base)-r['cost'] for k, r in runs.items()}
        offered = runs['cheap']['first'] < runs['intact']['first']
        accepted = runs['lookahead']['first'] < runs['intact']['first']
        if np.any(accepted & ~offered):
            raise ValueError('Lookahead cannot add opportunities.')
        scores['matched'] = matched(scores['intact'], scores['cheap'], offered, int(accepted.sum()))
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
