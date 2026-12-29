"""Separate amplitude and phase errors on periodic density fields."""
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from constrained_readout import predict
from fit_constraints import network
from simulate import check, simulate


def parts(prediction, truth):
    axes = (-2, -1)
    p, y = (np.fft.fft2(x, norm='ortho') for x in (prediction, truth))
    energy = (truth**2).sum(axis=axes)
    total = ((prediction-truth)**2).sum(axis=axes)
    offset = abs(p[:, 0, 0]-y[:, 0, 0])**2
    p[:, 0, 0] = y[:, 0, 0] = 0
    amplitude = ((abs(p)-abs(y))**2).sum(axis=axes)
    phase = 2*(abs(p)*abs(y)-(p*y.conj()).real).sum(axis=axes)
    np.testing.assert_allclose(total, offset+amplitude+phase, atol=1e-12, rtol=1e-12)
    return np.column_stack([offset, amplitude, phase, total])/energy[:, None]


def scenes(start):
    seen, reference = set(), None
    for base, count in [(51_000_000, 96), (52_000_000, 32), (53_000_000, 64), (start, 64)]:
        ids = range(base, base+count)
        for domain, width in [('ordinary', 1.), ('sharp', .5)]:
            frames, actions = simulate(ids, width)
            hashes = {}
            check(ids, frames, actions, hashes)
            if seen.intersection(hashes.values()):
                raise ValueError('Repeated initial density.')
            seen.update(hashes.values())
            if base == start:
                if reference is None:
                    reference = actions
                np.testing.assert_array_equal(actions, reference)
                yield domain, ids, torch.from_numpy(frames[:, :, 8]).flatten(0, 1), \
                    torch.from_numpy(actions[:, :, 8:16]).flatten(0, 1), frames[:, :, 16].reshape(-1, 24, 24).astype('f8')


@torch.no_grad()
def forecast(path, panel):
    state = load_file(path)
    model = network(state)
    for domain, ids, x, actions, truth in panel:
        for mode in ('raw', 'joint'):
            field = predict(model, state, x, actions, mode)[0].numpy()
            yield domain, ids, mode, field, truth


def measure(destination):
    panel = list(scenes(72_000_000))
    destination.mkdir(exist_ok=True)
    with (destination/'phase.csv').open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['model', 'seed', 'domain', 'mode', 'family', 'future', 'offset', 'amplitude', 'phase', 'total'])
        for path in sorted(Path('weights').glob('*.safetensors')):
            model, seed = path.stem.split('-s')
            for domain, ids, mode, field, truth in forecast(path, panel):
                for i, row in enumerate(parts(field, truth)):
                    writer.writerow([model, seed, domain, mode, ids[i//2], i%2, *row])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    measure(Path(sys.argv[1]))
