"""Paired physical transformations on a periodic grid with cell-centered velocities."""
import csv
from itertools import combinations
from pathlib import Path
import sys

import numpy as np

VIEWS = ('original', 'x', 'y', 'xy', 'swap', 'swap-x', 'swap-y', 'swap-xy')
WIDTHS = ('ordinary', 'sharp')
ARMS = ('direct', 'jepa')
METHODS = ('magnitude', 'density')


def transform(field, view, *, velocity=False):
    """Swap axes first. Reflect cell-centered velocity components along with their axes."""
    if view not in VIEWS:
        raise ValueError('Unknown orientation')
    spatial = np.moveaxis(field, -1, 0) if velocity else field
    if view.startswith('swap'):
        spatial = spatial.swapaxes(-2, -1)
        if velocity:
            spatial = spatial[::-1]
    for component, direction in enumerate('xy'):
        if direction in view:
            axis = -1-component
            spatial = np.flip(spatial, axis)
            if velocity:
                spatial = spatial.copy()
                spatial[component] *= -1
    return np.ascontiguousarray(np.moveaxis(spatial, 0, -1) if velocity else spatial)


def symmetry(frame, actions, truth, view):
    from simulate import step

    x = transform(frame, view)
    u = transform(actions, view, velocity=True)
    y = transform(truth, view)
    state, moved = frame.astype('f8'), x.astype('f8')
    for t in range(actions.shape[1]):
        state = step(state, actions[:, t].astype('f8'))
        moved = step(moved, u[:, t].astype('f8'))
        np.testing.assert_allclose(moved, transform(state, view), atol=1e-10, rtol=0, equal_nan=False)
    np.testing.assert_allclose(moved, y, atol=1e-6, rtol=0, equal_nan=False)
    return x, u, y


def gradient(field):
    return np.hypot(*[(np.roll(field, -1, i)-np.roll(field, 1, i))/2 for i in (-1, -2)])


def predict(model, state, frame, actions):
    import torch

    features = model(torch.from_numpy(frame), torch.from_numpy(actions), True).movedim(1, -1).double()
    magnitude, density = [(features @ state[k] + state[k+'_bias']).numpy() for k in METHODS]
    return np.stack([magnitude, gradient(density)])


def reductions(gap):
    """Axes are seed, method, family, command. Keep both commands in every subset."""
    if gap.shape != (12, 2, 64, 2) or not np.isfinite(gap).all():
        raise ValueError('Expected a complete finite twelve-pair panel')
    weights = np.zeros((924, 12))
    for index, chosen in enumerate(combinations(range(12), 6)):
        weights[index, list(chosen)] = 1/6
    subset = (weights @ gap.mean(axis=-1).reshape(12, -1)).reshape(924, 2, 64)
    flips = (subset[:, 0] < 0) & (subset[:, 1] > 0)
    return gap.mean(axis=0), flips.sum(axis=0)


def run(inputs, out):
    import torch
    from safetensors.torch import load_file
    from jepa import JEPA

    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    models = {}
    for name in sorted(inputs.glob('*.safetensors')):
        state = load_file(name)
        model = JEPA(16).eval().requires_grad_(False)
        model.load_state_dict({k: state[k] for k in model.state_dict()})
        models[name.stem] = model, state
    seeds = sorted({int(name.split('-s')[1]) for name in models})
    if len(models) != 24 or len(seeds) != 12:
        raise ValueError('Missing frozen fit')
    with (inputs/'families.csv').open() as f:
        reference = list(csv.DictReader(f))
    rows, errors = [], []
    with np.load(inputs/'test.npz') as panel:
        ids = panel['ids']
        np.testing.assert_array_equal(ids, [int(r['family']) for r in reference])
        actions = panel['actions'].reshape(128, 8, 24, 24, 2)
        for width in WIDTHS:
            frames = panel[width].reshape(128, 2, 24, 24)
            for view in VIEWS:
                x, u, y = symmetry(frames[:, 0], actions, frames[:, 1], view)
                truth = gradient(y.astype('f8'))
                denom = np.linalg.norm(truth, axis=(-2, -1))
                scores = np.empty((12, 2, 2, 64, 2))
                for i, seed in enumerate(seeds):
                    for j, arm in enumerate(ARMS):
                        predictions = predict(*models[f'{arm}-s{seed}'], x, u)
                        loss = np.linalg.norm(predictions-truth, axis=(-2, -1))/denom
                        scores[i, j] = loss.reshape(2, 64, 2)
                errors.append(scores)
                means, counts = reductions(100*(scores[:, 1]-scores[:, 0]))
                if view == 'original':
                    np.testing.assert_array_equal(counts, [int(r[width]) for r in reference])
                for i, family in enumerate(ids):
                    a, b = means[:, i]
                    rows.append(dict(width=width, view=view, family=family, magnitude=a.mean(), derived=b.mean(),
                                     magnitude_continue=a[0], magnitude_turn=a[1], derived_continue=b[0],
                                     derived_turn=b[1], subset_reversals=counts[i]))
    out.mkdir(exist_ok=True)
    np.savez(out/'errors.npz', ids=ids, seeds=seeds, views=VIEWS, widths=WIDTHS,
             scores=np.array(errors).reshape(2, 8, 12, 2, 2, 64, 2))
    with (out/'orientations.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
