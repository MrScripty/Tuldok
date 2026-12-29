"""Measure paired motion without shifting either forecast."""
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from jepa import JEPA
from pinned_probes import paired_error, periodic_displacement
from simulate import setup, step

IDS = range(80_000_000, 80_000_128)


def inputs():
    initial, commands = map(np.stack, zip(*(setup(i, .5) for i in IDS), strict=True))
    starts = {v.astype('f4').tobytes() for v in initial}
    if len(starts) != len(IDS):
        raise ValueError('Duplicate initial field.')
    for prefix, count in [(0, 256), (4, 32), (5, 64), (6, 96), (7, 32), (8, 64),
                          (51, 96), (52, 32), (53, 64), (76, 64), (77, 128), (78, 128), (79, 128)]:
        for i in range(count):
            for width in (.5, 1.):
                if setup(prefix*10**6+i, width)[0].astype('f4').tobytes() in starts:
                    raise ValueError('Family overlaps earlier scenes.')
    current = initial
    for t in range(8):
        current = step(current, commands[:, 0, t])
    return current, commands[:, :, 8:16]


def intervention(current, commands, strength):
    background = commands.mean(axis=1, keepdims=True)
    changed = background + strength*(commands-background)
    if strength == 1:
        changed = commands
    y = np.stack([current, current], axis=1)
    for t in range(8):
        y = step(y, changed[:, :, t])
    return torch.tensor(changed, dtype=torch.float32), torch.tensor(y, dtype=torch.float32).double()


def position(fields, direction):
    # Simulator branch zero is positive. The probe measures second minus first.
    axes = periodic_displacement(fields.flip(0), min_concentration=1e-6)['axes']
    weakest = min(c or 0 for axis in axes for c in axis['concentration'])
    if any(axis['cells'] is None for axis in axes):
        return None, None, weakest
    dy, dx = (axis['cells']/2 for axis in axes)
    u, v = direction
    return dx*u+dy*v, dy*u-dx*v, weakest


@torch.no_grad()
def run(folder):
    current, commands = inputs()
    direction = commands[:, 0].mean(axis=(2, 3)).sum(axis=1)
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    x = torch.tensor(current, dtype=torch.float32).repeat_interleave(2, dim=0)
    selected = [position(pair, d)[2] >= .15 for pair, d in zip(x.unflatten(0, (-1, 2)), direction, strict=True)]
    paths = sorted(Path('original').glob('*.safetensors'))
    if len(paths) != 36:
        raise ValueError('Expected 36 original fits.')
    folder.mkdir(exist_ok=True)
    with (folder/'strength.csv').open('x', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(('cohort arm seed family strength selected truth transverse concentration '
                         'predicted lateral minimum clipped clipped_lateral clipped_min gain response').split())
        for strength in (0., .25, .5, .75, 1.):
            u, y = intervention(current, commands, strength)
            centers = [position(pair, d) for pair, d in zip(y, direction, strict=True)]
            for path in paths:
                cohort, arm, seed = path.stem.split('-')
                state = load_file(path)
                model = JEPA(16).eval()
                model.load_state_dict({k: state[k] for k in model.state_dict()})
                h = model(x, u.flatten(0, 1), True).movedim(1, -1).double()
                fields = (h @ state['density'] + state['density_bias']).unflatten(0, (-1, 2))
                if not strength and not (torch.equal(fields[:, 0], fields[:, 1]) and torch.equal(y[:, 0], y[:, 1])):
                    raise ValueError('Different responses without steering.')
                for i, pair in enumerate(fields):
                    scores = paired_error(pair, y[i])
                    writer.writerow([cohort, arm, seed, IDS[i], strength, int(selected[i]), *centers[i],
                                     *position(pair, direction[i]), *position(pair.clamp_min(0), direction[i]),
                                     scores['gain'], scores['response']])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path(sys.argv[1]))
