"""Apply the same two frozen steering corrections to every original density and magnitude forecast."""
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from constrained_readout import predict
from fit_constraints import network
from fit_readouts import gradient
from simulate import check, setup, simulate


def kernel(distance):
    """Real periodic interpolation. Keep the alternating component fixed on this axis."""
    offsets = np.arange(24)[:, None] - np.arange(24)
    phase = (offsets - distance[:, None, None]) * (2*np.pi/24)
    return (1. + (-1.)**offsets + 2*sum(np.cos(k*phase) for k in range(1, 12))) / 24


def panels():
    ids = range(79_000_000, 79_000_128)
    fresh = {setup(i, .5)[0].astype('f4').tobytes() for i in ids}
    if len(fresh) != len(ids):
        raise ValueError('Repeated family start.')
    for prefix, count in [(0, 256), (4, 32), (5, 64), (6, 96), (7, 32), (8, 64),
                          (51, 96), (52, 32), (53, 64), (76, 64), (77, 128), (78, 128)]:
        for index in range(count):
            for width in (.5, 1.):
                if setup(prefix*10**6+index, width)[0].astype('f4').tobytes() in fresh:
                    raise ValueError('Family start overlaps an earlier panel.')
    frames, actions = simulate(ids, .5)
    check(ids, frames, actions, {})
    return (torch.from_numpy(frames[:, :, 8]).flatten(0, 1),
            torch.from_numpy(actions[:, :, 8:16]).flatten(0, 1),
            torch.from_numpy(frames[:, :, 16]).flatten(0, 1).double())


def loss(field, target):
    return torch.linalg.vector_norm(field-target, dim=(1, 2)) / torch.linalg.vector_norm(target, dim=(1, 2))


@torch.no_grad()
def run(weights, out):
    paths = sorted(weights.glob('*.safetensors'))
    if len(paths) != 36:
        raise ValueError('Need 36 frozen predictors.')
    x, u, y = panels()
    target = gradient(y)
    motion = u.double().mean(dim=(2, 3)).sum(dim=1).numpy()
    np.testing.assert_allclose(motion[::2], -motion[1::2], atol=1e-8)
    corrections = {}
    for name, scale in [('short', 41/192), ('long', 7/24)]:
        horizontal, vertical = map(kernel, (motion*scale).T)
        corrections[name] = torch.from_numpy(vertical), torch.from_numpy(horizontal.transpose(0, 2, 1))
    out.mkdir(exist_ok=True)
    with (out/'equal.csv').open('x', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow('cohort arm seed family future shift density derived learned'.split())
        for path in paths:
            cohort, arm, seed = path.stem.split('-')
            state = load_file(path)
            field, _, learned = predict(network(state), state, x, u, 'raw')
            for name in ('raw', 'short', 'long'):
                a, b = field, learned
                if name != 'raw':
                    left, right = corrections[name]
                    a, b = left @ field @ right, left @ learned @ right
                values = torch.stack([loss(a, y), loss(gradient(a), target), loss(b, target)], dim=1)
                if not torch.isfinite(values).all():
                    raise ValueError('Invalid relative error.')
                for i, scores in enumerate(values.tolist()):
                    writer.writerow([cohort, arm, seed, 79_000_000+i//2, i%2, name, *scores])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path('original'), Path(sys.argv[1]))
