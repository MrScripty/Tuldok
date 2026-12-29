"""Intervene on the input field and compare three subtractions, keeping midpoints fixed."""
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from jepa import JEPA
from simulate import simulate, step

PANELS = [('sharp', 82_000_000, .5), ('prior', 81_000_000, .5), ('ordinary', 82_000_000, 1.)]
REGIONS = ('front', 'core', 'background')


def masks(target):
    dx, dy = [(target.roll(-1, i)-target.roll(1, i))/2 for i in (-1, -2)]
    slope = torch.hypot(dx, dy)
    front = (slope >= .5*slope.amax((-2, -1), keepdim=True)).any(1)
    core = (target >= .25*target.amax((-2, -1), keepdim=True)).any(1) & ~front
    return torch.stack([front, core, ~(front | core)], 1)


def response(fields):
    return (fields[:, 0]-fields[:, 1])/2


def scores(pred, zero, target, groups):
    z = response(zero)
    err = response(pred)-response(target)
    terms = torch.stack([z.square(), 2*err*z, err.square(), (err-z).square(),
                         (err-z.roll((12, 12), (-2, -1))).square(), (err-z.roll(-1, 0)).square()], 1)
    norm = target.square().sum((1, 2, 3))/2
    values = groups.flatten(2).double() @ terms.flatten(2).transpose(1, 2)
    result = values/norm[:, None, None]
    if not result.isfinite().all():
        raise ValueError('Nonfinite score.')
    return result


def forecast(model, state, frame, u):
    h = model(frame, u, True).movedim(1, -1).double()
    return (h @ state['density'] + state['density_bias']).unflatten(0, (-1, 2))


@torch.no_grad()
def run(folder):
    paths = sorted(Path('original').glob('*.safetensors'))
    if len(paths) != 36:
        raise ValueError('Expected all 36 frozen models.')
    folder.mkdir(exist_ok=True)
    with (folder/'empty.csv').open('x', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow('cohort arm seed panel family region empty interaction raw matched shifted next'.split())
        for panel, start, width in PANELS:
            ids = range(start, start+128)
            frames, commands = simulate(ids, width)
            empty = np.zeros_like(frames[:, :, 8], dtype='f8')
            for t in range(8, 16):
                empty = step(empty, commands[:, :, t])
                if np.any(empty):
                    raise ValueError('Material created in the empty simulator control.')
            x = torch.from_numpy(frames[:, :, 8]).flatten(0, 1)
            y = torch.from_numpy(frames[:, :, 16]).double()
            u = torch.from_numpy(commands[:, :, 8:16]).flatten(0, 1)
            groups = masks(y)
            for path in paths:
                cohort, arm, seed = path.stem.split('-')
                state = load_file(path)
                model = JEPA(16).eval()
                model.load_state_dict({k: state[k] for k in model.state_dict()})
                pred = forecast(model, state, x, u)
                zero = forecast(model, state, torch.zeros_like(x), u)
                for family, values in zip(ids, scores(pred, zero, y, groups).tolist(), strict=True):
                    for region, row in zip(REGIONS, values, strict=True):
                        writer.writerow([cohort, arm, seed, panel, family, region, *row])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path(sys.argv[1]))
