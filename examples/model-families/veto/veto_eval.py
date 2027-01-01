"""Cross the original proposed thrusts with each policy's late veto."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from coasting_eval import panel
from common import seed, write
from swap_eval import rollout
import timing


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'veto' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    histories = json.loads(Path(__file__).with_name('scenarios.json').read_bytes())['panel']
    vetoes = json.loads(Path(__file__).with_name('vetoes.json').read_bytes())['panel']
    states = panel(717195)
    arrays, values = dict(states=states.numpy()), []
    arms = {'c': 'constant', 'k': 'clock'}
    for h, history in arms.items():
        actions = histories[f"timing-{history}-{cfg['seed']}"]['actions']
        for g, gate in arms.items():
            first = vetoes[f"timing-{gate}-{cfg['seed']}"][h]
            scenario = dict(actions=actions, first=first)
            for action in ('deliver', 'omit'):
                key = f'{h}{g}_{action}'
                arrays[key], costs = rollout(net, states, scenario, action == 'omit')
                values.extend(dict(case=f'pair-{i}', metric=key, value=c) for i, c in enumerate(costs))
    out.mkdir(exist_ok=True)
    np.savez(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
