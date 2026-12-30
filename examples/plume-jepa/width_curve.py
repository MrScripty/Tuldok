"""W72. Freeze the paired fits and vary geometry and material at fixed steering."""
import csv
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from jepa import JEPA
from material_response import cross, observations
from simulate import setup, step
from spatial_bands import gradient

WIDTHS = (.5, .625, .75, .875, 1., 1.125, 1.25)
CONTROLS = ('ordinary-low', 'sharp-high')
CONDITIONS = (*map(str, WIDTHS), *CONTROLS)
ARMS = ('direct', 'jepa')


def cases(ids):
    narrow, commands = observations(ids, .5)
    normal, reference = observations(ids, 1.)
    np.testing.assert_array_equal(commands, reference)
    for width in WIDTHS:
        observed, actions = observations(ids, width)
        np.testing.assert_array_equal(actions, commands)
        yield str(width), observed, commands
    crossed = {f'{shape}-{amount}': field for shape, amount, field, _ in cross(narrow, normal)}
    for name, target in zip(CONTROLS, (narrow, normal), strict=True):
        field = crossed[name]
        np.testing.assert_allclose(field.sum((1, 2)), target.sum((1, 2)), rtol=1e-12, atol=1e-12)
        yield name, field, commands


def score(models, seeds, observed, commands):
    n = len(observed)
    rho = np.repeat(observed[:, None], 2, axis=1)
    x = torch.from_numpy(rho.astype('f4')).flatten(0, 1)
    u = torch.from_numpy(commands[:, :, 8:16].astype('f4')).flatten(0, 1)
    for t in range(8, 16):
        rho = step(rho, commands[:, :, t])
    np.testing.assert_allclose(rho.sum((-2, -1)), np.repeat(observed.sum((-2, -1))[:, None], 2, 1),
                               rtol=1e-12, atol=1e-12)
    truth = gradient(rho.reshape(-1, 24, 24).astype('f4').astype('f8'))
    norm = np.linalg.norm(truth, axis=(-2, -1))
    if not (norm > 0).all():
        raise ValueError('Expected nonzero gradient energy in every future.')
    scores = np.empty((12, 2, 2, n, 2))
    for i, seed in enumerate(seeds):
        for j, arm in enumerate(ARMS):
            net, state = models[f'{arm}-s{seed}']
            h = net(x, u, True).movedim(1, -1).double()
            learned, density = [(h @ state[k] + state[k+'_bias']).numpy() for k in ('magnitude', 'density')]
            loss = np.linalg.norm(np.stack([learned, gradient(density)]) - truth, axis=(-2, -1))/norm
            scores[i, j] = loss.reshape(2, n, 2)
    return scores


def support(gaps):
    if gaps.ndim != 4 or gaps.shape[:2] != (12, 2) or gaps.shape[-1] != 2 or not np.isfinite(gaps).all():
        raise ValueError('Expected complete paired errors with both routes and commands.')
    draws = np.array(list(combinations(range(12), 6)))
    paired = gaps.mean(axis=-1)[draws].mean(axis=1)
    return ((paired[:, 0] < 0) & (paired[:, 1] > 0)).sum(axis=0)


def check_fresh(ids, previous):
    seen = {digest for group in previous.values() for digest in group.values()}
    used = {int(i) for group in previous.values() for i in group}
    for scene in ids:
        if scene in used:
            raise ValueError('Repeated scene ID.')
        used.add(scene)
        for width in WIDTHS:
            field, _ = setup(scene, width)
            digest = sha256(field.astype('f4').tobytes()).hexdigest()
            if digest in seen:
                raise ValueError('Repeated initial density.')
            seen.add(digest)


@torch.no_grad()
def run(inputs, out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    models = {}
    for path in sorted(inputs.glob('*.safetensors')):
        state = load_file(path)
        model = JEPA(16).eval()
        model.load_state_dict({k: state[k] for k in model.state_dict()})
        models[path.stem] = model, state
    with np.load(inputs/'original.npz') as archive:
        seeds = archive['seeds']
        np.testing.assert_array_equal(archive['ids'], np.arange(8_000_000, 8_000_064))
        np.testing.assert_array_equal(archive['widths'], ['ordinary', 'sharp'])
        np.testing.assert_equal(archive['views'][0], 'original')
        endpoints = archive['scores'][:, 0]
    if len(set(seeds)) != 12 or set(models) != {f'{a}-s{s}' for s in seeds for a in ARMS}:
        raise ValueError('Expected twelve complete pairs.')
    fresh = list(range(183_000_000, 183_000_256))
    check_fresh(fresh, json.loads((inputs/'scenes.json').read_bytes()))
    ids = list(range(8_000_000, 8_000_064)) + fresh
    blocks, rows = [], []
    for start in range(0, len(ids), 64):
        group = ids[start:start+64]
        block = []
        for expected, (name, x, u) in zip(CONDITIONS, cases(group), strict=True):
            if name != expected:
                raise ValueError('Unexpected intervention order.')
            scores = score(models, seeds, x, u)
            if start == 0 and name in ('1.0', '0.5'):
                np.testing.assert_allclose(scores, endpoints[int(name == '0.5')], rtol=0, atol=1e-12)
            block.append(scores)
            gaps = 100*(scores[:, 1]-scores[:, 0])
            means, counts = gaps.mean(axis=0), support(gaps)
            for i, family in enumerate(group):
                a, b = means[:, i]
                rows.append(dict(family=family, condition=name, mass=x[i].sum(), peak=x[i].max(),
                                 learned=a.mean(), derived=b.mean(), learned_continue=a[0], learned_turn=a[1],
                                 derived_continue=b[0], derived_turn=b[1], reversals=counts[i]))
        blocks.append(np.stack(block))
    out.mkdir(exist_ok=True)
    np.savez(out/'errors.npz', scores=np.concatenate(blocks, axis=-2), ids=ids, seeds=seeds, conditions=CONDITIONS)
    with (out/'curve.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
