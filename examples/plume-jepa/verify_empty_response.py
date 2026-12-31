"""Recover all W74 errors from the original replication export without a database."""
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from verify import JEPA, error, products, require
from verify_readouts import SEEDS, gradient
from simulate import setup, step

NAMES = ['full', 'three_quarters', 'half', 'quarter', 'matched']
ROUTES = ['learned', 'derived', 'density']


def check_summary(path, scores):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == 30, 'Expected all panel summaries.')
    for panel, blocks in zip(('previous', 'fresh'), np.split(scores, 2, axis=-2), strict=True):
        for name, level in zip(NAMES, blocks, strict=True):
            for i, route in enumerate(ROUTES):
                row = rows.pop(0)
                require((row['panel'], row['level'], row['route']) == (panel, name, route), 'Wrong summary row.')
                data = level[:, :, :, i]
                direct, jepa = data[:, :, -1].mean((0, 2, 3))*100
                gap = data[:, 0]-data[:, 1]
                b, o, r, actual = gap.mean((0, 2, 3))*100
                share = (o-b+actual-r)/2
                values = [float(row[k]) for k in ('direct', 'jepa', 'base', 'offset', 'remainder', 'gap')]
                np.testing.assert_allclose(values, [direct, jepa, b, share, actual-b-share, actual], rtol=0, atol=1e-9)


def sensitivity(scores):
    # Matched amount. Rows are paired fits. Never pool the two commands as independent fits.
    for i, route in enumerate(ROUTES):
        reference = scores[0, :, :, 3, i, 256:]
        full = 100*(reference[:, 0]-reference[:, 1]).mean(axis=-2)
        data = scores[-1, :, :, :, i, 256:]
        gap = 100*(data[:, 0]-data[:, 1]).mean(axis=-2)
        for group, rows in [('both', gap.mean(-1)), ('continue', gap[..., 0]), ('turn', gap[..., 1])]:
            b, o, r, actual = rows.T
            offset = (o-b+actual-r)/2
            prior = full.mean(-1) if group == 'both' else full[:, int(group == 'turn')]
            delta = actual-prior
            passed = []
            for j in range(12):
                lift = np.delete(delta, j).mean()
                passed.append(lift > 0 and np.delete(offset, j).mean() > lift/2)
            print(route, group, 'growth, target, offset, remainder', delta.mean(), (b-prior).mean(),
                  offset.mean(), (actual-b-offset).mean(), 'passing omissions', sum(passed), 'of 12',
                  'individual offset range', offset.min(), offset.max(),
                  'passing pairs', int(((delta > 0) & (offset > delta/2)).sum()))


def transport(rho, commands):
    for velocity in np.moveaxis(commands, 2, 0):
        updated = rho.copy()
        for axis, speed in [(-1, velocity[..., 0]), (-2, velocity[..., 1])]:
            diffusion = rho*(.015+.03*rho/(1+rho))
            right = diffusion+rho*speed.clip(min=0)
            left = diffusion+rho*(-speed).clip(min=0)
            updated += np.roll(right, 1, axis)+np.roll(left, -1, axis)-left-right
        rho = updated
    return rho


def reconstruct(ids, nets, scales, scores):
    start, actions = map(np.stack, zip(*(setup(int(key)) for key in ids), strict=True))
    low = np.array([setup(int(key), .5)[0].sum() for key in ids])
    np.testing.assert_array_equal(scales[:4], np.broadcast_to([[1], [.75], [.5], [.25]], scales[:4].shape))
    np.testing.assert_allclose(scales[4], low/start.sum((1, 2)), rtol=0, atol=1e-12)
    rho = np.repeat(start[:, None], 2, axis=1)
    u = torch.tensor(actions[:, :, 8:16], dtype=torch.float32).flatten(0, 1)
    observed = transport(rho, actions[:, :, :8])
    for t in range(8):
        rho = step(rho, actions[:, :, t])
    np.testing.assert_allclose(observed, rho, rtol=0, atol=1e-12)
    targets = []
    for scale in scales:
        future = rho*scale[:, None, None, None]
        check = transport(observed*scale[:, None, None, None], actions[:, :, 8:16])
        for t in range(8, 16):
            future = step(future, actions[:, :, t])
        np.testing.assert_allclose(future, check, rtol=0, atol=1e-12)
        density = future.reshape(-1, 24, 24).astype('f4').astype('f8')
        targets.append(np.stack([gradient(density), gradient(density), density]))
    observed = rho.reshape(-1, 24, 24)

    def estimate(frame):
        h = net(torch.tensor(frame, dtype=torch.float32), u, True).movedim(1, -1).numpy().astype('f8')
        learned, density = [h @ weights[k].numpy()+weights[k+'_bias'].item() for k in ('magnitude', 'density')]
        return np.stack([learned, gradient(density), density])

    for (i, j), (net, weights) in nets.items():
        blank, normal = estimate(np.zeros_like(observed)), estimate(observed)
        for level, scale in enumerate(scales):
            a = np.repeat(scale, 2)[:, None, None]
            truth = targets[level]
            predicted = estimate(observed*a)
            reference = normal*a
            linear = blank+(normal-blank)*a
            corrected = predicted-linear+reference
            expected = np.stack([error(p, truth) for p in (reference, linear, corrected, predicted)])
            np.testing.assert_allclose(scores[level, i, j].reshape(expected.shape), expected,
                                       atol=1e-9, rtol=0, equal_nan=False)


@torch.no_grad()
def verify(replication, export):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(replication)
    root = products(export)['steps/response', '']
    with np.load(root/'errors.npz') as archive:
        scores, scales = archive['scores'], archive['scales']
        ids = np.r_[183_000_000:183_000_256, 197_000_000:197_000_256]
        for name, expected in dict(ids=ids, seeds=SEEDS, levels=NAMES, routes=ROUTES, arms=['direct', 'jepa'],
                                   cells=['base', 'offset', 'remainder', 'actual']).items():
            np.testing.assert_array_equal(archive[name], expected)
    require(scores.shape == (5, 12, 2, 4, 3, 512, 2) and np.isfinite(scores).all(), 'Incomplete score grid.')
    require(scales.shape == (5, 512), 'Incomplete scale grid.')
    nets = {}
    for i, seed in enumerate(SEEDS):
        for j, arm in enumerate(('direct', 'jepa')):
            state = load_file(runs[f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
            model = JEPA(16).eval()
            model.load_state_dict({k: state[k] for k in model.state_dict()})
            nets[i, j] = model, state
    for start in range(0, len(ids), 64):
        section = slice(start, start+64)
        reconstruct(ids[section], nets, scales[:, section], scores[..., section, :])
    check_summary(root/'summary.csv', scores)
    print('Verified', scores.size, 'relative errors and 30 summary rows.')
    sensitivity(scores)


if __name__ == '__main__':
    verify(*map(Path, sys.argv[1:]))
