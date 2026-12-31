"""W74. Attribute loss of scale consistency at fixed plume shape."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

LEVELS = ('full', 'three_quarters', 'half', 'quarter', 'matched')
ROUTES = ('learned', 'derived', 'density')
ARMS = ('direct', 'jepa')


def errors(full, empty, prediction, fraction, target):
    norm = np.linalg.norm(target, axis=(-2, -1))
    base = full*fraction
    offset = empty*(1-fraction)
    fields = np.stack((base, base+offset, prediction-offset, prediction))
    if not (norm > 0).all() or not np.isfinite(norm).all() or not np.isfinite(fields).all():
        raise ValueError('Expected finite fields and nonzero targets.')
    return np.linalg.norm(fields-target, axis=(-2, -1))/norm


def contributions(values):
    base, offset, rest, total = values
    return base, (offset-base+total-rest)/2, (rest-base+total-offset)/2, total


def score(ids, models):
    from material_response import observations
    from simulate import step
    from spatial_bands import gradient
    import torch

    normal, commands = observations(ids, 1.)
    sharp, other = observations(ids, .5)
    np.testing.assert_array_equal(commands, other)
    ratio = sharp.sum((1, 2))/normal.sum((1, 2))
    if not np.all((ratio > 0) & (ratio < 1)):
        raise ValueError('Expected less material at half width.')
    scales = np.stack([np.full(len(ids), k) for k in (1., .75, .5, .25)] + [ratio])
    u = torch.from_numpy(commands[:, :, 8:16].astype('f4')).flatten(0, 1)
    x = np.repeat(normal, 2, axis=0)

    def predict(net, state, frame):
        h = net(torch.from_numpy(frame.astype('f4')), u, True).movedim(1, -1).double()
        learned, density = [(h @ state[k] + state[k+'_bias']).numpy() for k in ('magnitude', 'density')]
        return np.stack((learned, gradient(density), density))

    targets = []
    for scale in scales:
        rho = np.repeat((normal*scale[:, None, None])[:, None], 2, axis=1)
        for t in range(8, 16):
            rho = step(rho, commands[:, :, t])
        # The density-dependent diffusivity conserves mass but changes shape.
        mass = np.repeat((normal.sum((1, 2))*scale)[:, None], 2, axis=1)
        np.testing.assert_allclose(rho.sum((-2, -1)), mass, atol=1e-12, rtol=1e-12)
        y = rho.reshape(-1, 24, 24).astype('f4').astype('f8')
        g = gradient(y)
        targets.append(np.stack((g, g, y)))

    scores = np.empty((5, 12, 2, 4, 3, len(ids), 2))
    for (seed, arm), model in models.items():
        full = predict(*model, x)
        empty = predict(*model, x*0)
        for level, scale in enumerate(scales):
            a = np.repeat(scale, 2)[:, None, None]
            prediction = predict(*model, x*a) if level else full
            values = errors(full, empty, prediction, a, targets[level])
            scores[level, seed, arm] = values.reshape(4, 3, len(ids), 2)
    return scores, scales


def summary(scores):
    for panel, section in [('previous', slice(0, 256)), ('fresh', slice(256, None))]:
        for level, block in zip(LEVELS, scores, strict=True):
            for i, route in enumerate(ROUTES):
                values = block[:, :, :, i, section, :].mean(axis=(-2, -1))*100
                direct, jepa = values.mean(axis=0)
                gap = values[:, 0]-values[:, 1]
                base, offset, rest, total = contributions(gap.mean(axis=0))
                yield (panel, level, route, direct[-1], jepa[-1], base, offset, rest, total)


def run(inputs, out):
    from jepa import JEPA
    from safetensors.torch import load_file
    from simulate import setup
    import torch

    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with np.load(inputs/'curve.npz') as ref:
        seeds = ref['seeds']
        np.testing.assert_array_equal(ref['ids'][64:], np.arange(183_000_000, 183_000_256))
        np.testing.assert_array_equal(ref['conditions'][[4, 7]], ['1.0', 'ordinary-low'])
        endpoints = ref['scores'][[4, 7], ..., 64:, :]
    if len(seeds) != 12 or len(set(seeds)) != 12:
        raise ValueError('Expected twelve distinct seed pairs.')
    ids = np.r_[183_000_000:183_000_256, 197_000_000:197_000_256]
    scenes = json.loads((inputs/'scenes.json').read_bytes())
    used = {int(i) for group in scenes.values() for i in group}
    seen = {digest for group in scenes.values() for digest in group.values()}
    for scene in ids:
        field, _ = setup(int(scene))
        digest = sha256(field.astype('f4').tobytes()).hexdigest()
        if scene in used or digest in seen:
            raise ValueError('Repeated family or initial field.')
        used.add(scene)
        seen.add(digest)
    models = {}
    for i, seed in enumerate(seeds):
        for j, arm in enumerate(ARMS):
            state = load_file(inputs/f'{arm}-s{seed}.safetensors')
            model = JEPA(16).eval()
            model.load_state_dict({key: state[key] for key in model.state_dict()})
            models[i, j] = model, state
    with torch.no_grad():
        blocks = [score(batch.tolist(), models) for batch in np.split(ids, 8)]
    scores = np.concatenate([b[0] for b in blocks], axis=-2)
    scales = np.concatenate([b[1] for b in blocks], axis=-1)
    np.testing.assert_allclose(scores[[0, 4], :, :, 3, :2, :256], endpoints, atol=1e-12, rtol=0)
    out.mkdir(exist_ok=True)
    np.savez(out/'errors.npz', scores=scores, scales=scales, ids=ids, seeds=seeds,
             levels=LEVELS, routes=ROUTES, arms=ARMS, cells=['base', 'offset', 'remainder', 'actual'])
    with (out/'summary.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow('panel level route direct jepa base offset remainder gap'.split())
        writer.writerows(summary(scores))


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
