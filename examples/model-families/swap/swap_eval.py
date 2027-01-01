"""Fix the source state and proposed action before changing the responder."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from coasting_eval import decisions, panel
from common import seed, write
import control
import timing


def rollout(net, states, scenario, omit):
    planned = torch.tensor(scenario['actions'], dtype=torch.long)
    planned = torch.cat((planned, -planned))
    first = torch.tensor(scenario['first']).repeat(2)
    x, v = states.unbind(1)
    commands, costs = [], []
    for step, command in enumerate(planned.T):
        if omit:
            command = torch.where(step == first, 0, command)
        if step:
            coast, direction = decisions(net, x, v, 0.)
            command = torch.where(step > first, torch.where(coast, 0, direction), command)
        x, v, cost = control.transition(x, v, command)
        commands.append(command)
        costs.append(cost)
    actions = torch.stack(commands, 1).to(torch.int8).numpy()
    totals = torch.stack(costs, 1).sum(1).reshape(2, -1)
    if not np.array_equal(actions[512:], -actions[:512]) or not torch.equal(totals[0], totals[1]):
        raise ValueError('Mirrored episodes disagree.')
    return actions, totals.mean(0).tolist()


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'swap' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    scenarios = json.loads(Path(__file__).with_name('scenarios.json').read_bytes())['panel']
    states = panel(717195)
    arrays, values = dict(states=states.numpy()), []
    for source in ('constant', 'clock'):
        scenario = scenarios[f"timing-{source}-{cfg['seed']}"]
        for action in ('deliver', 'omit'):
            key = f'{source}_{action}'
            arrays[key], costs = rollout(net, states, scenario, action == 'omit')
            values.extend(dict(case=f'pair-{i}', metric=key, value=c) for i, c in enumerate(costs))
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
