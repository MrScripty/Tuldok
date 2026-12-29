"""Calibrate one displacement along the spatial mean command and one across it."""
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


def panel(start, count, width):
    ids = range(start, start+count)
    frames, commands = simulate(ids, width)
    check(ids, frames, commands, {})
    x = torch.from_numpy(frames[:, :, 8]).flatten(0, 1)
    u = torch.from_numpy(commands[:, :, 8:16]).flatten(0, 1)
    y = frames[:, :, 16].reshape(-1, 24, 24).astype('f8')
    return x, u, y


def directions(u):
    motion = u.double().mean(dim=(2, 3)).sum(dim=1).numpy()
    np.testing.assert_allclose(motion[::2], -motion[1::2], atol=1e-8)
    return motion, np.column_stack([-motion[:, 1], motion[:, 0]])


def translate(spectrum, distance):
    """Distance is ordered (column, row). A positive shift moves values to larger indices."""
    k = np.fft.fftfreq(24)
    k[12] = 0
    ramps = np.exp(-2j*np.pi*distance[:, :, None]*k)
    shifted = np.fft.ifft2(spectrum*ramps[:, 0, None, :]*ramps[:, 1, :, None])
    if np.max(np.abs(shifted.imag)) > 1e-10:
        raise ValueError('Translation did not preserve a real field.')
    return shifted.real


def error(p, y):
    return ((p-y)**2).sum(axis=(1, 2))/(y*y).sum(axis=(1, 2))


def calibrate(p, y, direction):
    spectrum = np.fft.fft2(p)
    grid = [0.] + [sign*i/16 for i in range(1, 17) for sign in (1, -1)]
    return min(grid, key=lambda a: error(translate(spectrum, a*direction), y).mean())


def measurements(p, learned, y, displacement):
    field = translate(np.fft.fft2(p), displacement)
    direct = translate(np.fft.fft2(learned), displacement)
    target = gradient(torch.from_numpy(y)).numpy()
    derived = gradient(torch.from_numpy(field)).numpy()
    return np.column_stack([error(field, y), error(derived, target), error(direct, target)])


def distinct():
    seen = set()
    for base, count in ((51, 96), (52, 32), (53, 64), (72, 64), (73, 64),
                        (74, 64), (75, 64), (76, 64), (77, 128)):
        for index in range(count):
            for width in (1., .5):
                key = setup(base*10**6+index, width)[0].astype('f4').tobytes()
                if key in seen:
                    raise ValueError('Repeated initial state.')
                seen.add(key)


@torch.no_grad()
def run(folder):
    distinct()
    paths = sorted(Path('weights').glob('*.safetensors'))
    if len(paths) != 24:
        raise ValueError('Need all twelve pairs.')
    folder.mkdir(exist_ok=True)
    with (folder/'motion.csv').open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow('arm seed domain family future method coefficient density derived learned'.split())
        for domain, width in [('ordinary', 1.), ('sharp', .5)]:
            x, u, y = panel(76_000_000, 64, width)
            axes = directions(u)
            scales = {}
            for path in paths:
                state = load_file(path)
                p = predict(network(state), state, x, u, 'raw')[0].numpy()
                scales[path] = [calibrate(p, y, axis) for axis in axes]
            x, u, y = panel(77_000_000, 128, width)
            along, across = directions(u)
            for path in paths:
                state = load_file(path)
                p, _, learned = predict(network(state), state, x, u, 'raw')
                arm, seed = path.stem.split('-s')
                a, b = scales[path]
                for name, coefficient, direction in [('raw', 0., along), ('along', a, along), ('across', b, across)]:
                    rows = measurements(p.numpy(), learned.numpy(), y, coefficient*direction)
                    for i, row in enumerate(rows):
                        writer.writerow([arm, seed, domain, 77_000_000+i//2, i%2, name, coefficient, *row])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path(sys.argv[1]))
