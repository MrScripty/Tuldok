"""Hold each trained steering policy fixed and intervene on its action rule."""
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


def handover(number):
    x, v = control.starts(512, torch.Generator().manual_seed(number))
    for _ in range(10):
        x, v, _ = control.transition(x, v, -(x+3*v).sign())
    return torch.stack([x, v], 1)


def reflected_choice(logits, x, v):
    left, coast, right = logits.unbind(1)
    action = (right > left).long() - (left > right).long()
    # Prefer coasting on ties involving coast. Otherwise break a thrust
    # tie toward the origin, coasting if the state is its own reflection.
    toward = -torch.where(x != 0, x, v).sign().long()
    action = torch.where(right == left, toward, action)
    return torch.where(coast >= torch.maximum(left, right), 0, action)


def rollout(net, states, tick, rule):
    x, v = states.unbind(1)
    z = torch.full_like(x, tick)
    if rule == 'center':
        origin = net(torch.stack([torch.zeros_like(x), torch.zeros_like(x), z], 1))[0]
        offset = (origin[2]-origin[0])/2
    costs, actions = [], []
    for _ in range(10):
        logits = net(torch.stack([x, 5*v, z], 1))
        if rule == 'reflect':
            other = net(torch.stack([-x, -5*v, z], 1)).flip(1)
            command = reflected_choice((logits+other)/2, x, v)
        else:
            if rule == 'center':
                logits[:, 0] += offset
                logits[:, 2] -= offset
            command = logits.argmax(1)-1
        x, v, cost = control.transition(x, v, command)
        actions.append(command)
        costs.append(cost)
    return torch.stack(actions, 1), torch.stack(costs, 1).sum(1)


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'reflection' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    fresh, old = handover(717193), handover(92651)
    panel = torch.cat([fresh, -fresh])
    arrays = dict(fresh=fresh.numpy(), old=old.numpy())
    values = []
    for key, tick, rule in [('zero', 0., 'raw'), ('centered', 0., 'center'), ('symmetric', 0., 'reflect'),
                            ('late', -10/19, 'raw'), ('late_centered', -10/19, 'center'),
                            ('late_symmetric', -10/19, 'reflect'), ('original', 0., 'raw'), ('corrected', 0., 'reflect')]:
        paired = key not in ('original', 'corrected')
        actions, costs = rollout(net, panel if paired else old, tick, rule)
        if paired:
            costs = costs.view(2, 512).mean(0)
            if rule == 'reflect' and not torch.equal(actions[512:], -actions[:512]):
                raise ValueError('Reflected actions disagree.')
        arrays[key] = actions.to(torch.int8).numpy()
        if paired:
            values.extend(dict(case=f'pair-{i}', metric=key, value=c) for i, c in enumerate(costs.tolist()))
        else:
            arrays[key+'_cost'] = costs.numpy()
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
