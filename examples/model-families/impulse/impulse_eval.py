"""Surprise the controller immediately after its one optional coast decision."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
import torch

from control import transition
from fork_eval import controller, decide, paths, starts, step

PANELS = range(722001, 722005)
PUSH = 0.0225


def finish(net, states, offer, commands, push, feedback):
    """Both paths see the same push, after paying for the offer command."""
    x, v = (u.expand(2, -1) for u in states.unbind(1))
    available = torch.ones_like(offer, dtype=torch.bool)
    actions, costs = [], []
    for tick in range(10):
        a = commands[:, :, tick].long()
        if feedback:
            keep, veto, spend = step(net, x[0], v[0], x[1], v[1])
            skip = (tick > offer) & available & veto & keep.ne(0)
            available &= ~skip
            pair = torch.stack((torch.where(skip, 0, keep), spend))
            a = torch.where(tick > offer, pair, a)
        x, v, paid = transition(x, v, a)
        v = torch.where(tick == offer, v+push, v)
        actions.append(a)
        costs.append(paid)
    return torch.stack(actions, 2).to(torch.int8), torch.stack(costs, 2)


def measure(net, states):
    offer, commands, costs = paths(net, states)
    data = dict(offer=offer, commands=commands, costs=costs)
    actions, clean = finish(net, states, offer, commands, 0, True)
    if not torch.equal(actions, commands) or not torch.equal(clean, costs):
        raise ValueError('Feedback without a disturbance must reproduce both plans.')
    for mode in ('fixed', 'live'):
        for sign, push in [('minus', -PUSH), ('plus', PUSH)]:
            actions, paid = finish(net, states, offer, commands, push, mode == 'live')
            data[f'{mode}_{sign}'] = paid.double().sum(2)
            if mode == 'live':
                data[f'actions_{sign}'] = actions
    for depth, steps in [('deep', 4), ('complete', 10)]:
        spend = decide(offer, commands, costs, steps)['skip']
        data[depth] = spend
        for mode in ('clean', 'fixed', 'live'):
            pair = (costs.double().sum(2) if mode == 'clean' else
                    (data[f'{mode}_minus'] + data[f'{mode}_plus']) / 2)
            data[f'{mode}_{depth}'] = torch.where(spend, pair[1], pair[0])
    return data


@torch.inference_mode()
def score(path, subject, benchmark, out):
    if benchmark != 'impulse':
        raise ValueError('Expected impulse.')
    net = controller(path, subject)
    arrays, values = {}, []
    for number in PANELS:
        states, mirror = starts(number)
        data = measure(net, states)
        reflected = measure(net, mirror)
        prefix = f'{number}-'
        arrays[prefix+'states'] = states.numpy()
        for key, tensor in data.items():
            other = reflected[key.replace('minus', 'plus') if 'minus' in key else key.replace('plus', 'minus')]
            if not torch.equal(tensor, -other if key.startswith(('commands', 'actions')) else other):
                raise ValueError(f'Reflection changed {key}.')
            arrays[prefix+key] = tensor.numpy()
            if key.endswith(('_deep', '_complete')):
                values.extend(dict(case=prefix+str(i), metric=key, value=value)
                              for i, value in enumerate(tensor.tolist()))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    with (out/'results.json').open('x') as target:
        json.dump(dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                       commit='', produced=date.today().isoformat(), values=values),
                  target, separators=(',', ':'), allow_nan=False)


if __name__ == '__main__':
    score(Path(sys.argv[1]), *sys.argv[2:4], Path(sys.argv[4]))
