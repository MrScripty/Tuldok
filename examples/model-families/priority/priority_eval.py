"""Change allocation inside a fixed per-tick planning budget."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import FunctionType

import numpy as np
from safetensors import safe_open
import torch

from common import seed
import margin_eval as planner
from priority_rules import POLICIES, schedule


def allocate(gap, rule, draw):
    return torch.tensor(schedule(gap.tolist(), rule), dtype=torch.long)


# Supply a policy without changing the archived evaluator used by earlier studies.
selective = FunctionType(planner.drive.__code__, dict(vars(planner), allocate=allocate))


def run(net, states, rule, number):
    drive = planner.drive if rule in ('short', 'deep') else selective
    batches = []
    with net.register_forward_pre_hook(lambda _, args: batches.append(len(args[0]))):
        result = drive(net, states, rule, number)
    return dict(result, batches=torch.tensor(batches))


def evaluate(net, states, number):
    data = dict(states=states.numpy(), zero=planner.ordinary(net, states, 'zero')[0])
    for key in ('intact', 'cheap'):
        data[key] = planner.rollout(net, states, key)['actions']
    scores = {}
    for key in ('short', 'deep', *POLICIES):
        result, mirror = [run(net, half, key, number) for half in states.chunk(2)]
        for field, tensor in result.items():
            if not torch.equal(tensor, -mirror[field] if field == 'actions' else mirror[field]):
                raise ValueError(f'Reflection changed {key} {field}.')
            data[key+'_'+field] = tensor.numpy()
        scores[key] = data[key+'_cost']
    for key in POLICIES:
        if not np.array_equal(data[key+'_batches'], data['order_near_batches']):
            raise ValueError('Different network call shapes.')
    return data, scores


@torch.inference_mode()
def score(path, subject, benchmark, out):
    choice = json.loads(Path(__file__).with_name('choices.json').read_bytes())['choices'][subject]
    if benchmark != 'priority' or sha256(path.read_bytes()).hexdigest() != choice['weights']:
        raise ValueError('Expected the original controller.')
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if cfg['signal'] != 'clock' or subject != f"timing-clock-{cfg['seed']}":
            raise ValueError('Expected a countdown controller.')
        seed(cfg['seed'])
        net = planner.timing.model(cfg, None)
        net.load_state_dict({key: f.get_tensor(key) for key in f.keys()})
    net.eval()
    arrays, readings = {}, []
    for number in range(720701, 720705):
        original = planner.panel(number)
        for speed, factor in [('base', 1.), ('fast', 1.5)]:
            states = original.clone()
            states[:, 1] *= factor
            data, scores = evaluate(net, states, number)
            label = f'{speed}-{number}-'
            arrays.update({label+k: v for k, v in data.items()})
            readings.extend(dict(case=label+str(i), metric=k, value=float(x))
                            for k, costs in scores.items() for i, x in enumerate(costs))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    with (out/'results.json').open('x') as target:
        json.dump(dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                       commit='', produced=date.today().isoformat(), values=readings),
                  target, separators=(',', ':'), allow_nan=False)


if __name__ == '__main__':
    score(Path(sys.argv[1]), *sys.argv[2:4], Path(sys.argv[4]))
