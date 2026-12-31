"""Reconstruct the crossed steering experiment from trusted saved products."""
import hashlib
from itertools import combinations, product
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1

LEVELS = (101, 106, 111, 116)
AXES = ('init', 'starts', 'seed')
METRICS = ('late', 'total')


def fingerprint(weights):
    h = hashlib.sha256()
    for key, tensor in sorted(weights.items()):
        a = tensor.numpy()
        h.update(json.dumps([key, a.shape, a.dtype.str]).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def replay(states, actions, tensors, clock):
    x, v = states.T
    paid = np.zeros(len(x), dtype=float)
    for t, action in enumerate(actions.T, 20-actions.shape[1]):
        z = np.full_like(x, (19-2*t)/19 if clock else 0.)
        features = torch.from_numpy(np.column_stack([x, v*5, z]))
        hidden = torch.nn.functional.linear(features, tensors['0.weight'], tensors['0.bias']).tanh()
        scores = torch.nn.functional.linear(hidden, tensors['2.weight'], tensors['2.bias'])
        np.testing.assert_array_equal(scores.argmax(1).numpy()-1, action)
        a = action.astype(np.float32)
        v = .9*v + .045*a
        x = x+v
        paid += x*x + .4*(v*v) + .002*a*a
    return paid


def decompose(grid):
    """Subtract each lower-order term explicitly, then reconstruct the grid."""
    center = grid.mean()
    residuals, parts = {}, {}
    total = np.sum((grid-center)**2)
    for n in (1, 2, 3):
        for axes in combinations(range(3), n):
            other = tuple(i for i in range(3) if i not in axes)
            delta = grid.mean(axis=other, keepdims=True)-center
            for subset, effect in residuals.items():
                if set(subset) < set(axes):
                    delta = delta-effect
            residuals[axes] = delta
            key = '+'.join(AXES[i] for i in axes)
            parts[key] = float(np.sum(np.broadcast_to(delta, grid.shape)**2)/total) if total else None
    np.testing.assert_allclose(center+sum(residuals.values()), grid, rtol=0, atol=1e-12)
    if total:
        np.testing.assert_allclose(sum(parts.values()), 1., rtol=0, atol=1e-10)
    parts['interactions'] = sum(v for k, v in parts.items() if '+' in k) if total else None
    flips = {}
    for i, key in enumerate(AXES):
        pairs = list(combinations(np.moveaxis(grid, i, 0), 2))
        flips[key] = sum(int((np.sign(a)*np.sign(b) < 0).sum()) for a, b in pairs)
    return dict(mean=float(center), wins=int((grid < 0).sum()), ties=int((grid == 0).sum()),
                shares=parts, flips=flips)


def inspect(outputs):
    torch.set_num_threads(1)
    evidence = v1.verify_saved_benchmark_inputs(outputs, 'sources')
    items = {p['run_id']: p for p in evidence['products']}
    assert len(evidence['roots']) == 128 and len(items) == 256
    x, v = (torch.rand(2, 512, generator=torch.Generator().manual_seed(81629))*2-1).numpy()
    v = v*.18
    initial = np.column_stack([x, v])
    for _ in range(10):
        v = .9*v - .045*np.sign(x+3*v)
        x = x+v
    mid = np.column_stack([x, v])
    rows, generators = {}, {}
    for run in evidence['roots']:
        row = items[run]
        name = row['subject']
        fit = row['inputs']['{recipe}']['run_id']
        assert items[fit]['reference'] == 'recipes/'+name and name not in rows
        trace = [json.loads(line) for line in (outputs/fit/'trace.jsonl').read_text().splitlines()]
        assert [t['step'] for t in trace] == list(range(1, 361))
        stream = [t['draws'] for t in trace]
        assert stream == generators.setdefault(name.split('-')[-1], stream)
        weights = load_file(outputs/fit/'model.safetensors')
        digest = fingerprint(weights)
        assert digest == json.loads((outputs/fit/'fit.json').read_bytes())['weights']
        raw = json.loads((outputs/run/'results.json').read_bytes())['values']
        values = {(r['metric'], r['case']): r['value'] for r in raw}
        assert len(raw) == len(values) == 1024
        means = {}
        with np.load(outputs/run/'episodes.npz') as data:
            np.testing.assert_array_equal(initial, data['initial'])
            np.testing.assert_array_equal(mid, data['mid'])
            for key in METRICS:
                assert data[key].shape == (512, 10 if key == 'late' else 20)
                paid = replay(mid if key == 'late' else initial, data[key], weights, name.startswith('grid-clock-'))
                saved = [values[key, f'start-{i}'] for i in range(512)]
                np.testing.assert_allclose(paid, saved, atol=1e-5, rtol=0)
                means[key] = float(np.mean(saved))
        rows[name] = dict(fit=fit, evaluation=run, weights=digest, means=means)
    assert len(set(t[0] for t in generators.values())) == 4
    results = {}
    for key in METRICS:
        grids = {}
        for arm in ('constant', 'clock'):
            values = [rows[f'grid-{arm}-{a}-{b}-{c}']['means'][key] for a, b, c in product(LEVELS, repeat=3)]
            grids[arm] = np.array(values).reshape(4, 4, 4)
        gap = grids['clock']-grids['constant']
        omissions = [dict(factor=name, omitted=level, **decompose(np.delete(gap, j, axis=i)))
                     for i, name in enumerate(AXES) for j, level in enumerate(LEVELS)]
        results[key] = dict(**decompose(gap), omissions=omissions, gaps=gap.tolist(),
                            means={a: float(g.mean()) for a, g in grids.items()})
    return dict(results=results, runs=rows)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for verification.')
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2))
