"""Replay the same vehicles in different batches without changing the planner."""
from datetime import date
import json
from pathlib import Path
import sys
from types import FunctionType

import numpy as np
from safetensors import safe_open
import torch

import margin_eval as planner
from common import seed, write


def allocate(gap, rule, draw):
    return torch.arange(len(gap) if len(gap) >= 4 else 0)


# Bind just the allocation choice, leaving the inherited planner unchanged.
group = FunctionType(planner.drive.__code__, dict(vars(planner), allocate=allocate))


def run(net, states, batches, rule, number):
    sizes = []
    drive = group if rule == 'group' else planner.drive
    with net.register_forward_pre_hook(lambda _, args: sizes.append(len(args[0]))):
        parts = [drive(net, states[ids], rule, number) for ids in batches]
    order = batches.flatten().argsort()
    result = {k: torch.cat([piece[k] for piece in parts])[order] for k in parts[0]}
    result['work'] = torch.tensor([len(sizes), sum(sizes)])
    return result


def evaluate(net, number):
    states = planner.panel(number)
    data = {'states': states.numpy(), 'zero': planner.ordinary(net, states, 'zero')[0]}
    for key in ('intact', 'cheap'):
        data[key] = planner.rollout(net, states, key)['actions']
    ids = torch.arange(512)
    scores = {}
    for layout, batches in [('full', ids[None]), ('blocks', ids.view(4, 128)), ('deal', ids.view(128, 4).T)]:
        for rule in ('short', 'deep', 'group'):
            label = rule+'_'+layout
            values = run(net, states[:512], batches, rule, number)
            mirror = run(net, states[512:], batches, rule, number)
            for k, value in values.items():
                if not torch.equal(value, -mirror[k] if k == 'actions' else mirror[k]):
                    raise ValueError(f'Reflection discrepancy in {label} {k}')
                data[label+'_'+k] = value.numpy()
            scores[label] = values['cost'].numpy()
    return data, scores


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if (benchmark != 'cohort' or cfg['signal'] != 'clock' or cfg['seed'] not in range(301, 325)
                or subject != f"timing-clock-{cfg['seed']}"):
            raise ValueError('Expected a Steering depth countdown model.')
        seed(cfg['seed'])
        net = planner.timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    arrays, values = {}, []
    for number in range(720301, 720305):
        data, scores = evaluate(net, number)
        arrays.update({f'{number}_{key}': value for key, value in data.items()})
        values.extend(dict(case=f'p{number}-{i}', metric=k, value=float(v))
                      for k, row in scores.items() for i, v in enumerate(row))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
