"""Expected cost savings with the learned number of omissions fixed per panel."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from coasting_eval import panel, rollout
from common import seed, write
from feedback_eval import delayed, first_omission
import timing


def expected_savings(actions, first, gains):
    count = np.count_nonzero(actions, axis=1)
    chosen = first < actions.shape[1]
    which = np.flatnonzero(chosen)
    if (first < 0).any() or (first > actions.shape[1]).any() or (actions[which, first[which]] == 0).any():
        raise ValueError('A skip must replace a nonzero command.')
    # Uniform over eligible starts, then uniform within that start.
    per_start = np.where(actions != 0, gains, 0).sum(1)/np.maximum(1, count)
    fraction = len(which)/max(1, np.count_nonzero(count))
    learned = np.zeros(len(first))
    learned[which] = gains[which, first[which]]
    return dict(lottery=fraction*per_start, selected=chosen*per_start, learned=learned)


def evaluate(net, states):
    actions, original = rollout(net, states, 'zero')
    skipped, actual = rollout(net, states, 'once')
    planned = torch.from_numpy(actions).long()
    first = first_omission(planned, torch.from_numpy(skipped)).numpy()
    if not np.array_equal(first[:512], first[512:]):
        raise ValueError('Different decision times for reflected starts.')
    commands, costs = [], []
    for step in range(actions.shape[1]):
        episode, cost = delayed(net, states, planned, torch.full((len(states),), step), 0)
        commands.append(episode)
        costs.append(cost)
    gains = np.array(original)[:, None]-np.array(costs).T
    scores = expected_savings(actions[:512], first[:512], gains)
    np.testing.assert_array_equal(scores['learned'], np.array(original)-actual)
    return scores, dict(states=states.numpy(), zero=actions, once=skipped,
                        commands=np.stack(commands), gains=gains)


@torch.inference_mode()
def score(path, subject, benchmark, out):
    with safe_open(path, framework='pt', device='cpu') as f:
        cfg = json.loads(f.metadata()['settings'])
        if benchmark != 'lottery' or subject != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected subject or benchmark.')
        seed(cfg['seed'])
        net = timing.model(cfg, None)
        net.load_state_dict({k: f.get_tensor(k) for k in f.keys()})
    net.eval()
    values, arrays = [], {}
    for label, number in [('fresh', 717196), ('old', 717195)]:
        scores, paths = evaluate(net, panel(number))
        arrays.update({label+'_'+key: value for key, value in paths.items()})
        for key, savings in scores.items():
            values.extend(dict(case=f'{label}-{i}', metric=key, value=float(v))
                          for i, v in enumerate(savings))
    out.mkdir(exist_ok=True)
    np.savez_compressed(out/'episodes.npz', **arrays)
    write(out/'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                                   commit='', produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:4], Path(sys.argv[4]))
