"""Measure request changes on calibration trips or costs on fresh trips."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from priority_eval import evaluate, planner, run, schedule, seed


def demand(net, states, number):
    original, mirror = [run(net, half, 'short', number) for half in states.chunk(2)]
    for key in ('offer', 'gap'):
        if not torch.equal(original[key], mirror[key]):
            raise ValueError('Reflection changed an opportunity.')
    offer, gap = original['offer'], original['gap']
    changed = torch.zeros(len(offer), dtype=torch.int8)
    for tick in range(8):
        at = (offer == tick).nonzero().flatten()
        gaps = gap[at].tolist()
        gained = set(schedule(gaps, 'close_reverse')) - set(schedule(gaps, 'order_reverse'))
        if gained:
            changed[at[sorted(gained)]] = 1
    data = dict(states=states.numpy(), offer=offer.numpy(), gap=gap.numpy(), replaced=changed.numpy())
    return data, dict(replaced=data['replaced'])


@torch.inference_mode()
def score(path, subject, benchmark, out):
    start, measure = {'demand': (720801, demand), 'transfer': (720901, evaluate)}[benchmark]
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if (cfg['signal'] != 'clock' or not 401 <= cfg['seed'] <= 424
                or subject != f"timing-clock-{cfg['seed']}"):
            raise ValueError('Expected a fresh countdown controller.')
        seed(cfg['seed'])
        net = planner.timing.model(cfg, None)
        net.load_state_dict({key: f.get_tensor(key) for key in f.keys()})
    net.eval()
    arrays, readings = {}, []
    for number in range(start, start+4):
        states = planner.panel(number)
        states[:, 1] *= 1.5
        data, scores = measure(net, states, number)
        prefix = f'{number}-'
        arrays.update({prefix+k: v for k, v in data.items()})
        readings.extend(dict(case=prefix+str(i), metric=k, value=float(x))
                        for k, costs in scores.items() for i, x in enumerate(costs))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    with (out/'results.json').open('x') as target:
        json.dump(dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                       commit='', produced=date.today().isoformat(), values=readings),
                  target, separators=(',', ':'), allow_nan=False)


if __name__ == '__main__':
    score(Path(sys.argv[1]), *sys.argv[2:4], Path(sys.argv[4]))
