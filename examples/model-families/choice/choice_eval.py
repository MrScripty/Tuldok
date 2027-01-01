"""Replay both rules on fresh starts. Select by a frozen digest lookup."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

import gate_eval as gate
from common import seed, write


@torch.inference_mode()
def score(path, subject, benchmark, out):
    choice = json.loads(Path(__file__).with_name('choices.json').read_bytes())['choices'][subject]
    if benchmark != 'choice' or sha256(path.read_bytes()).hexdigest() != choice['weights']:
        raise ValueError('Expected the model used for calibration.')
    rule = choice['rule']
    if rule not in ('near', 'reverse'):
        raise ValueError('Invalid frozen rule.')
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if cfg['signal'] != 'clock' or subject != f"timing-clock-{cfg['seed']}":
            raise ValueError('Expected a countdown controller.')
        seed(cfg['seed'])
        net = gate.planner.timing.model(cfg, None)
        net.load_state_dict({key: f.get_tensor(key) for key in f.keys()})
    net.eval()
    arrays, values = {}, []
    for number in range(720501, 720505):
        states = gate.planner.panel(number)
        data = dict(states=states.numpy(), zero=gate.planner.ordinary(net, states, 'zero')[0])
        for key in ('intact', 'cheap'):
            data[key] = gate.planner.rollout(net, states, key)['actions']
        scores = {}
        for key in ('short', 'deep', 'near', 'reverse'):
            result, mirror = [gate.run(net, side, torch.arange(512)[None], key, number)
                              for side in states.chunk(2)]
            for field, tensor in result.items():
                if not torch.equal(tensor, -mirror[field] if field == 'actions' else mirror[field]):
                    raise ValueError('Reflection changed the trip.')
                arrays[f'{number}_{key}_{field}'] = tensor.numpy()
            scores[key] = result['cost']
        scores['chosen'] = scores[rule]
        arrays.update({f'{number}_{k}': v for k, v in data.items()})
        values.extend(dict(case=f'p{number}-{i}', metric=k, value=float(x))
                      for k, costs in scores.items() for i, x in enumerate(costs))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(Path(sys.argv[1]), *sys.argv[2:4], Path(sys.argv[4]))
