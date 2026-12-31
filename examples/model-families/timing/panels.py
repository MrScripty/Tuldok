"""Post hoc input intervention on both training cohorts and both handover panels."""
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch
from torch.nn.functional import linear

from tuldok_project import v1


def handover(seed):
    x, v = torch.rand(2, 512, generator=torch.Generator().manual_seed(seed))*2-1
    v = v*.18
    for _ in range(10):
        v = .9*v - .045*(x+3*v).sign()
        x = x+v
    return x, v


def steer(states, weights, signal):
    x, v = states
    decisions, costs = [], []
    for _ in range(10):
        features = [x, 5*v]
        if signal is not None:
            features.append(torch.full_like(x, signal))
        z = torch.stack(features, dim=1)
        h = linear(z, weights['0.weight'], weights['0.bias']).tanh()
        a = linear(h, weights['2.weight'], weights['2.bias']).argmax(1)-1
        v = .9*v + .045*a
        x = x+v
        decisions.append(a)
        costs.append(x.square()+.4*v.square()+.002*a.square())
    return torch.stack(decisions, 1).numpy(), torch.stack(costs, 1).sum(1).double().mean().item()


def fold(weights, signal):
    # At a fixed reading t, the time column contributes a constant t*w to each hidden bias.
    return {**weights, '0.weight': weights['0.weight'][:, :2].contiguous(),
            '0.bias': weights['0.bias'] + signal*weights['0.weight'][:, 2]}


def compare(directory, benchmark):
    archive = v1.verify_saved_benchmark_inputs(directory, benchmark)
    products = {r['run_id']: r for r in archive['products']}
    earlier = benchmark == 'horizons'
    original = 81629 if earlier else 92651
    panels = {seed: handover(seed) for seed in (81629, 92651)}
    readings = dict(zero=0., late=-10/19, early=10/19)
    folded = {seed: [] for seed in panels}
    rows = {}
    for run in archive['roots']:
        item = products[run]
        _, arm, pair = item['subject'].split('-', 2)
        if arm == 'shuffle':
            continue
        fit = item['inputs']['{recipe}']['run_id']
        if products[fit]['reference'] != 'recipes/'+item['subject'] or arm not in ('clock', 'constant'):
            raise ValueError('Unmatched policy.')
        weights = load_file(directory/fit/'model.safetensors', device='cpu')
        if arm in rows.setdefault(pair, {}):
            raise ValueError('Repeated training cell.')
        row = rows[pair][arm] = {}
        with np.load(directory/run/'episodes.npz') as saved:
            for seed, states in panels.items():
                row[seed] = {}
                for key, signal in readings.items():
                    decisions, row[seed][key] = steer(states, weights, signal)
                    if arm == 'clock' and key == 'late':
                        reduced, cost = steer(states, fold(weights, signal), None)
                        folded[seed].append((np.count_nonzero(reduced != decisions), abs(cost-row[seed][key])))
                    if seed == original:
                        if earlier and (arm, key) in [('clock', 'late'), ('constant', 'zero')]:
                            np.testing.assert_array_equal(decisions, saved['frozen'])
                        if not earlier and key in ('zero', 'late'):
                            np.testing.assert_array_equal(decisions, saved['zero' if key == 'zero' else 'fixed'])
    if len(rows) != (64 if earlier else 32):
        raise ValueError('Expected both complete training cohorts.')
    results = []
    for seed in panels:
        def gap(clock, control):
            return np.array([r['clock'][seed][clock]-r['constant'][seed][control] for r in rows.values()])

        zero = gap('zero', 'zero')
        frozen = gap('late', 'zero')
        results.append(dict(panel=seed, pairs=len(rows), zero=zero.mean(), frozen=frozen.mean(),
                            late_both=gap('late', 'late').mean(), early=gap('early', 'zero').mean(),
                            clock_input_effect=(frozen-zero).mean(),
                            switches=int((frozen*zero < 0).sum()),
                            folded_changed_commands=int(sum(x for x, _ in folded[seed])),
                            folded_max_cost_gap=max(x for _, x in folded[seed])))
    return results


if __name__ == '__main__':
    torch.set_num_threads(1)
    print(json.dumps(dict(earlier=compare(Path(sys.argv[1]), 'horizons'),
                          fresh=compare(Path(sys.argv[2]), 'timing')), indent=2, allow_nan=False))
