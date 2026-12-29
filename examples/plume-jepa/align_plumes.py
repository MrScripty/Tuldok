"""Oracle test of global translation on a periodic field. Uses the true future."""
import csv
from pathlib import Path
import sys

import numpy as np
import torch

from simulate import setup
from spatial_phase import forecast, scenes


def align(prediction, truth):
    """Return errors before and after optimizing integer or quarter-cell displacement."""
    axes = (-2, -1)
    n = 24
    energy = (truth**2).sum(axis=axes)
    p, y = (np.fft.fft2(x, norm='ortho') for x in (prediction, truth))
    p[:, 0, 0] = y[:, 0, 0] = 0
    centered = (abs(p-y)**2).sum(axis=axes)
    # Remove Nyquist lines where fractional phase shifts could break conjugate symmetry.
    for field in (p, y):
        field[:, n//2, :] = field[:, :, n//2] = 0
    cross = p.conj()*y
    padded = np.pad(np.fft.fftshift(cross, axes=axes), [(0, 0), (36, 36), (36, 36)])
    corr = np.fft.ifft2(np.fft.ifftshift(padded, axes=axes), norm='forward').real
    best = corr.reshape(len(corr), -1).argmax(axis=1)
    shifts = np.stack(np.unravel_index(best, corr.shape[1:]), axis=1)
    shifts = ((shifts+48) % 96 - 48)/4
    before = (abs(p-y)**2).sum(axis=axes)

    def aligned(step):
        gain = corr[:, ::step, ::step].max(axis=axes)-corr[:, 0, 0]
        return before-2*gain

    errors = np.column_stack([centered-before, before, aligned(4), aligned(1)])/energy[:, None]
    return np.column_stack([errors, shifts])


def run(destination):
    used = set()
    for start in (72_000_000, 73_000_000):
        for family in range(start, start+64):
            for width in (1., .5):
                field = setup(family, width)[0].astype('f4').tobytes()
                if field in used:
                    raise ValueError('Repeated initial density across experiments.')
                used.add(field)
    panel = list(scenes(73_000_000))
    destination.mkdir(exist_ok=True)
    with (destination/'alignment.csv').open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['model', 'seed', 'domain', 'mode', 'family', 'future',
                         'excluded', 'before', 'integer', 'quarter', 'dy', 'dx'])
        for path in sorted(Path('weights').glob('*.safetensors')):
            model, seed = path.stem.split('-s')
            for domain, ids, mode, field, truth in forecast(path, panel):
                for i, row in enumerate(align(field, truth)):
                    writer.writerow([model, seed, domain, mode, ids[i//2], i%2, *row])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path(sys.argv[1]))
