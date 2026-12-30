"""Reconstruct every W72 intervention, score, command gap and six-pair count offline."""
import argparse
import csv
from itertools import combinations
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from verify import JEPA, error, products, require
from verify_readouts import gradient, SEEDS
from simulate import setup, step

NAMES = ('0.5', '0.625', '0.75', '0.875', '1.0', '1.125', '1.25', 'ordinary-low', 'sharp-high')


def forward(field, actions):
    for u in np.moveaxis(actions, 2, 0):
        field = step(field, u)
    return field


def panels(ids):
    fields = {}
    commands = None
    for key in NAMES:
        if key in ('ordinary-low', 'sharp-high'):
            a, b = ('1.0', '0.5') if key == 'ordinary-low' else ('0.5', '1.0')
            shape = fields[a]/fields[a].sum((-2, -1), keepdims=True)
            x = shape*fields[b].sum((-2, -1), keepdims=True)
        else:
            states, u = map(np.stack, zip(*(setup(int(i), float(key)) for i in ids), strict=True))
            if commands is None:
                commands = u
            np.testing.assert_array_equal(commands, u)
            x = forward(np.broadcast_to(states[:, None], (len(ids), 2, 24, 24)), u[:, :, :8])
            np.testing.assert_array_equal(x[:, 0], x[:, 1])
            fields[key] = x
        u = commands[:, :, 8:16]
        y = forward(x, u).astype('f4').reshape(-1, 24, 24)
        yield key, x, torch.tensor(u, dtype=torch.float32).flatten(0, 1), gradient(y.astype('f8'))


def verify_rows(rows, name, ids, scores, x):
    gaps = (scores[:, 1]-scores[:, 0])*100
    means = gaps.mean(axis=0)
    counts = np.zeros(len(ids), dtype=int)
    for subset in combinations(range(12), 6):
        a, b = gaps[list(subset)].mean(axis=-1).mean(axis=0)
        counts += (a < 0) & (b > 0)
    keys = ('mass', 'peak', 'learned', 'derived', 'learned_continue', 'learned_turn',
            'derived_continue', 'derived_turn')
    for i, family in enumerate(ids):
        row = rows.pop((name, family))
        require(int(row['reversals']) == counts[i], 'Incorrect subset count.')
        expected = [x[i, 0].sum(), x[i, 0].max(), *means[:, i].mean(axis=-1), *means[:, i].ravel()]
        np.testing.assert_allclose([float(row[k]) for k in keys], expected, rtol=0, atol=1e-9, equal_nan=False)


@torch.no_grad()
def verify(replication, export):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(replication)
    output = products(export)['steps/curve', '']
    families = np.r_[8_000_000:8_000_064, 183_000_000:183_000_256]
    with np.load(output/'errors.npz') as saved:
        np.testing.assert_array_equal(saved['ids'], families)
        np.testing.assert_array_equal(saved['seeds'], SEEDS)
        np.testing.assert_array_equal(saved['conditions'], NAMES)
        scores = saved['scores']
    require(scores.shape == (9, 12, 2, 2, 320, 2) and np.isfinite(scores).all(), 'Invalid score tensor.')
    with (output/'curve.csv').open() as f:
        data = list(csv.DictReader(f))
    rows = {(r['condition'], int(r['family'])): r for r in data}
    require(len(rows) == len(data) == 2880, 'Missing or repeated family.')
    nets = {}
    for i, seed in enumerate(SEEDS):
        for j, arm in enumerate(('direct', 'jepa')):
            folder = runs[f'recipes/{arm}-s{seed}', '']
            state = load_file(folder/'probe.safetensors')
            net = JEPA(16).eval()
            net.load_state_dict({k: state[k] for k in net.state_dict()})
            nets[i, j] = net, state
    target_norms = np.empty((len(NAMES), len(families), 2))
    for start in range(0, len(families), 64):
        ids = families[start:start+64]
        for c, (name, x, u, y) in enumerate(panels(ids)):
            batch = scores[c, ..., start:start+64, :]
            verify_rows(rows, name, ids, batch, x)
            target_norms[c, start:start+64] = np.linalg.norm(y, axis=(-2, -1)).reshape(64, 2)
            frame = torch.tensor(x, dtype=torch.float32).flatten(0, 1)
            for (i, j), (net, state) in nets.items():
                h = net(frame, u, True).movedim(1, -1).numpy().astype('f8')
                for k, route in enumerate(('magnitude', 'density')):
                    prediction = h @ state[route].numpy()+state[route+'_bias'].item()
                    estimate = gradient(prediction) if k else prediction
                    np.testing.assert_allclose(error(estimate, y), batch[i, j, k].ravel(),
                                               rtol=0, atol=1e-9, equal_nan=False)
    require(not rows, 'Unexpected rows.')
    print('Verified', scores.size, 'scores and', len(data), 'family comparisons.')

    summarize(scores, target_norms)


def summarize(scores, norms):
    # The last two axes index families and commands. The first 64 are exploratory.
    for name in ('1.0', 'ordinary-low'):
        i = NAMES.index(name)
        target = norms[i, 64:]
        relative = scores[i, ..., 64:, :]
        print(name, 'fresh families, mean target norm', target.mean())
        for metric, values in [('relative', relative), ('RMSE', relative*target/24)]:
            direct, jepa = values.mean(axis=(0, 4))
            split = (jepa[0] < direct[0]) & (jepa[1] > direct[1])
            print(metric, 'direct', direct.mean(axis=1), 'JEPA', jepa.mean(axis=1),
                  'families with split', int(split.sum()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('replication', 'export'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    verify(args.replication, args.export)
