"""Spend extra predictions only at selected coast decisions."""
from datetime import date
import json
from pathlib import Path
from random import Random
import sys

import numpy as np
from safetensors import safe_open
import torch

from coasting_eval import decisions, panel, rollout as ordinary
from common import seed, write
from control import transition
from lookahead_eval import proposal, rollout
import timing

RULES = ('short', 'deep', 'close', 'far', 'random')


def allocate(gap, rule, draw):
    count = len(gap)
    if rule == 'short':
        return torch.empty(0, dtype=torch.long)
    if rule == 'deep':
        return torch.arange(count)
    if rule == 'random':
        return torch.tensor(Random(draw).sample(range(count), count//4), dtype=torch.long)
    if rule not in ('close', 'far'):
        raise ValueError('Unknown forecast allocation.')
    return gap.abs().argsort(descending=rule == 'far', stable=True)[:count//4]


def advance(net, x, v, y, w, available):
    """Move the two predicted states forward one command each."""
    z = torch.zeros_like(x)
    late = torch.full_like(x, -10/19)

    def both(a, b, tick):
        return torch.stack((a, 5*b, tick), 1), torch.stack((-a, -5*b, tick), 1)

    queries = (*both(x, v, z), *both(x, v, late), *both(y, w, z))
    a, b, c, d, e, f = net(torch.cat(queries)).chunk(6)

    def action(pos, vel, direct, mirror):
        left, coast, right = ((direct+mirror.flip(1))/2).unbind(1)
        toward = -torch.where(pos != 0, pos, vel).sign().long()
        thrust = torch.where(left == right, toward, (right > left).long()*2-1)
        wait = coast >= torch.maximum(left, right)
        return torch.where(wait, 0, thrust), wait

    keep, _ = action(x, v, a, b)
    _, veto = action(x, v, c, d)
    spend, _ = action(y, w, e, f)
    suppress = available & veto & (keep != 0)
    x, v, first = transition(x, v, torch.where(suppress, 0, keep))
    y, w, second = transition(y, w, spend)
    return first.double()-second.double(), (x, v, y, w, available & ~suppress)


def drive(net, states, rule, number):
    x, v = states.unbind(1)
    first = torch.full_like(x, 10, dtype=torch.long)
    offer = first.clone()
    gap = torch.zeros_like(x, dtype=torch.float64)
    extended = torch.zeros_like(x, dtype=torch.bool)
    actions, costs = [], []
    for t in range(10):
        action = proposal(net, x, v)
        veto, _ = decisions(net, x, v, -10/19)
        eligible = (first == 10) & (action != 0)
        skip = eligible & veto
        go = transition(x, v, action)
        coast = transition(x, v, torch.zeros_like(action))
        saving = go[2].double()-coast[2].double()
        idx = (eligible & ~veto & (offer == 10) & (saving > 0)).nonzero().flatten()
        if len(idx):
            offer[idx] = t
            if t < 9:
                delta, next_pair = advance(net, go[0][idx], go[1][idx], coast[0][idx], coast[1][idx],
                                           torch.ones_like(idx, dtype=torch.bool))
                saving[idx] += delta
            gap[idx] = saving[idx]
            if t < 8:
                take = allocate(gap[idx], rule, 10*number+t)
                if len(take):
                    chosen = idx[take]
                    extended[chosen] = True
                    pair = tuple(field[take] for field in next_pair)
                    for _ in range(min(2, 8-t)):
                        delta, pair = advance(net, *pair)
                        saving[chosen] += delta
            skip[idx] = saving[idx] > 0
        first[skip] = t
        action = torch.where(skip, 0, action)
        x, v, cost = transition(x, v, action)
        actions.append(action)
        costs.append(cost)
    return dict(actions=torch.stack(actions, 1).to(torch.int8), first=first, gap=gap, offer=offer,
                extended=extended, cost=torch.stack(costs, 1).sum(1).double())


def evaluate(net, states, number):
    arrays = {'states': states.numpy(), 'zero': ordinary(net, states, 'zero')[0]}
    for path in ('intact', 'cheap'):
        arrays[path] = rollout(net, states, path)['actions']
    scores = {}
    for rule in RULES:
        sizes = []
        with net.register_forward_pre_hook(lambda _, args: sizes.append(len(args[0]))):
            result = drive(net, states[:512], rule, number)
        reverse = drive(net, states[512:], rule, number)
        for key, value in result.items():
            if not torch.equal(value, -reverse[key] if key == 'actions' else reverse[key]):
                raise ValueError('Reflected steering results disagree.')
            if key in ('gap', 'offer'):
                if key in arrays and not np.array_equal(arrays[key], value.numpy()):
                    raise ValueError('Policies reached different first opportunities.')
                arrays[key] = value.numpy()
            else:
                arrays[rule+'_'+key] = value.numpy()
        arrays[rule+'_work'] = np.array([len(sizes), sum(sizes)])
        scores[rule] = result['cost'].numpy()
    expected = scores['short'].copy()
    for t in range(8):
        mask = arrays['offer'] == t
        count = int(mask.sum())
        if count:
            expected[mask] += (scores['deep'][mask]-scores['short'][mask])*((count//4)/count)
    scores['uniform'] = expected
    return arrays, scores


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if (benchmark != 'margin' or cfg['signal'] != 'clock' or cfg['seed'] not in range(301, 325)
                or subject != f"timing-clock-{cfg['seed']}"):
            raise ValueError('Expected a Steering depth countdown model.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    arrays, values = {}, []
    for number in range(719301, 719305):
        data, scores = evaluate(net, panel(number), number)
        arrays.update({f'{number}_{key}': value for key, value in data.items()})
        values.extend(dict(case=f'p{number}-{i}', metric=k, value=float(v))
                      for k, row in scores.items() for i, v in enumerate(row))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
