"""Cross observed plume shape with total material at fixed commands."""
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from jepa import JEPA
from simulate import setup, step


def observations(ids, width):
    rho, u = map(np.stack, zip(*(setup(i, width) for i in ids), strict=True))
    np.testing.assert_array_equal(u[:, 0, :8], u[:, 1, :8])
    for t in range(8):
        rho = step(rho, u[:, 0, t])
    return rho, u


def cross(sharp, ordinary):
    low, high = (x.sum((1, 2), keepdims=True) for x in (sharp, ordinary))
    if not np.all((0 < low) & (low < high)):
        raise ValueError('Require positive sharp and greater ordinary mass in every family.')
    for shape, rho, base in [('sharp', sharp, low), ('ordinary', ordinary, high)]:
        for amount, total in [('low', low), ('high', high)]:
            ratio = total/base
            observed = rho*ratio
            np.testing.assert_allclose(observed.sum((1, 2), keepdims=True), total, atol=1e-12, rtol=1e-12)
            yield shape, amount, observed, ratio.ravel()


def panel(ids):
    sharp, u = observations(ids, .5)
    ordinary, other = observations(ids, 1.)
    np.testing.assert_array_equal(u, other)
    cases = {}
    for shape, amount, observed, ratio in cross(sharp, ordinary):
        rho = np.repeat(observed[:, None], 2, axis=1)
        x = torch.tensor(rho, dtype=torch.float32).flatten(0, 1)
        for t in range(8, 16):
            rho = step(rho, u[:, :, t])
        y = torch.tensor(rho, dtype=torch.float32).double()
        cases[shape, amount] = x, y, ratio
    return torch.tensor(u[:, :, 8:16], dtype=torch.float32).flatten(0, 1), cases


def response(fields):
    return (fields[:, 0]-fields[:, 1])/2


def predict(net, state, x, u):
    h = net(x, u, True).movedim(1, -1).double()
    return response((h @ state['density'] + state['density_bias']).unflatten(0, (-1, 2)))


def terms(p, z, target):
    t = response(target)
    error = p-t
    values = torch.stack([target.square().sum(1)/2, error.square(), (error-z).square(),
                          z.square(), 2*p*z, 2*t*z], dim=-1).sum((1, 2))
    if not values.isfinite().all() or (values[:, 0] <= 0).any():
        raise ValueError('Invalid response or energy.')
    return values


@torch.no_grad()
def run(folder):
    paths = sorted(Path('original').glob('*.safetensors'))
    if len(paths) != 36:
        raise ValueError('Expected 36 original fits.')
    folder.mkdir(exist_ok=True)
    with (folder/'amount.csv').open('x', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(('cohort seed arm panel family shape amount multiplier peak '
                         'energy raw corrected empty prediction truth').split())
        for name, start in [('fresh', 83_000_000), ('prior', 82_000_000)]:
            ids = range(start, start+128)
            u, cases = panel(ids)
            for path in paths:
                cohort, arm, seed = path.stem.split('-')
                state = load_file(path)
                model = JEPA(16).eval()
                model.load_state_dict({k: state[k] for k in model.state_dict()})
                z = predict(model, state, torch.zeros_like(cases['sharp', 'low'][0]), u)
                for (shape, amount), (x, target, ratio) in cases.items():
                    fields = terms(predict(model, state, x, u), z, target)
                    peaks = x[::2].amax((1, 2)).tolist()
                    for i, factor, peak, row in zip(ids, ratio, peaks, fields.tolist(), strict=True):
                        writer.writerow([cohort, seed, arm, name, i, shape, amount, factor, peak, *row])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path(sys.argv[1]))
