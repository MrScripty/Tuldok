"""Verify transformed runs independently using quarter-turns and a diagonal mirror."""
import argparse
import csv
from itertools import combinations
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from verify import JEPA, products, require
from verify_readouts import gradient, panel, SEEDS

# Number of counterclockwise quarter-turns after an optional diagonal reflection.
OPERATIONS = {'original': (0, False), 'x': (3, True), 'y': (1, True), 'xy': (2, False),
              'swap': (0, True), 'swap-x': (3, False), 'swap-y': (1, False), 'swap-xy': (2, True)}


def reorient(frame, actions, truth, name):
    turns, diagonal = OPERATIONS[name]

    def grid(a):
        return np.rot90(a.swapaxes(-1, -2) if diagonal else a, turns, (-2, -1)).copy()

    u, v = (grid(actions[..., k]) for k in (0, 1))
    if diagonal:
        u, v = v, u
    for _ in range(turns):
        u, v = v, -u
    return grid(frame), np.stack([u, v], axis=-1), grid(truth)


def verify_rows(filename, scores, ids):
    with filename.open() as stream:
        data = list(csv.DictReader(stream))
    rows = {(r['width'], r['view'], int(r['family'])): r for r in data}
    require(len(rows) == len(data) == 1024, 'Incomplete orientation table')
    for w, width in enumerate(('ordinary', 'sharp')):
        for i, name in enumerate(OPERATIONS):
            delta = 100*(scores[w, i, :, 1]-scores[w, i, :, 0])
            cells = delta.mean(axis=0)
            pooled = delta.mean(axis=-1)
            halves = np.stack([pooled[list(group)].mean(axis=0) for group in combinations(range(12), 6)])
            count = ((halves[:, 0] < 0) & (halves[:, 1] > 0)).sum(axis=0)
            for f, family in enumerate(ids):
                row = rows[width, name, family]
                require(int(row['subset_reversals']) == count[f], 'Incorrect half-panel count')
                expected = [*cells[:, f].mean(axis=-1), *cells[:, f].ravel()]
                keys = ['magnitude', 'derived', 'magnitude_continue', 'magnitude_turn',
                        'derived_continue', 'derived_turn']
                np.testing.assert_allclose([float(row[k]) for k in keys], expected, atol=1e-9, rtol=0)


@torch.no_grad()
def verify(replication, export):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(replication)
    result = products(export)['steps/orientation', '']
    ids = np.arange(8_000_000, 8_000_064)
    with np.load(result/'errors.npz') as record:
        np.testing.assert_array_equal(record['seeds'], SEEDS)
        np.testing.assert_array_equal(record['ids'], ids)
        np.testing.assert_array_equal(record['views'], list(OPERATIONS))
        np.testing.assert_array_equal(record['widths'], ['ordinary', 'sharp'])
        scores = record['scores']
    require(scores.shape == (2, 8, 12, 2, 2, 64, 2) and np.isfinite(scores).all(), 'Invalid error array')
    expected = np.empty_like(scores)
    for w, width in enumerate(('ordinary', 'sharp')):
        frame, actions, truth = panel(runs['datasets/plumes', ''], 'test', ids, width)
        views = [reorient(frame.numpy(), actions.numpy(), truth, name) for name in OPERATIONS]
        for i, seed in enumerate(SEEDS):
            for arm, label in enumerate(('direct', 'jepa')):
                subject = f'{label}-s{seed}'
                saved = runs['benchmarks/test', subject]/'fields.npz'
                state = load_file(runs['recipes/'+subject, '']/'probe.safetensors')
                model = JEPA(16).eval()
                model.load_state_dict({k: state[k] for k in model.state_dict()})
                for v, (x, u, y) in enumerate(views):
                    phi = model(torch.from_numpy(x), torch.from_numpy(u), True).movedim(1, -1).numpy().astype('f8')
                    target = gradient(y)
                    for k, route in enumerate(('magnitude', 'density')):
                        prediction = phi @ state[route].numpy()+state[route+'_bias'].item()
                        if k == 1:
                            prediction = gradient(prediction)
                        if v == 0:
                            with np.load(saved) as baseline:
                                np.testing.assert_allclose(prediction, baseline[width+'_'+route], atol=1e-9, rtol=0)
                                np.testing.assert_allclose(target, baseline[width+'_truth'], atol=1e-9, rtol=0)
                        ratio = ((prediction-target)**2).sum((1, 2))/(target**2).sum((1, 2))
                        expected[w, v, i, arm, k] = np.sqrt(ratio).reshape(64, 2)
    np.testing.assert_allclose(100*scores, 100*expected, atol=1e-9, rtol=0)
    verify_rows(result/'orientations.csv', expected, ids)
    print('Verified', scores.size, 'scores. Max difference in points', np.max(abs(100*(scores-expected))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('replication', 'export'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    verify(args.replication, args.export)
