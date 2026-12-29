"""Learn one periodic displacement per model, then evaluate it on new families."""
import csv
from pathlib import Path
import sys

import numpy as np
import torch

from simulate import setup
from spatial_phase import forecast, scenes


def errors(p, y):
    # Explicit phase ramps. Negative and positive frequencies are paired.
    k = np.r_[0:12, -11:0]
    basis = np.exp(-2j*np.pi*np.outer(k, np.arange(24))/24)/np.sqrt(24)
    a, b = (basis @ z @ basis.T for z in (p, y))
    a[:, 0, 0] = b[:, 0, 0] = 0
    axes = (1, 2)
    ramp = np.exp(-2j*np.pi*np.outer(np.arange(-48, 48)/4, k)/24)
    power = (abs(a)**2+abs(b)**2).sum(axis=axes)
    dot = (ramp @ (a*b.conj()) @ ramp.T).real
    return (power[:, None, None]-2*dot)/(y*y).sum(axis=axes, keepdims=True)


def calibrate(p, y):
    risk = errors(p, y).mean(axis=0)
    return np.unravel_index(risk.argmin(), risk.shape)


def run(destination):
    seen = set()
    for start in range(72, 76):
        for i in range(64):
            for width in (1., .5):
                x = setup(start*10**6+i, width)[0].astype('f4').tobytes()
                if x in seen:
                    raise ValueError('Repeated initial field.')
                seen.add(x)
    calibration = list(scenes(74_000_000))
    held = list(scenes(75_000_000))
    destination.mkdir(exist_ok=True)
    with (destination/'fixed.csv').open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['model', 'seed', 'domain', 'mode', 'family', 'future', 'dy', 'dx', 'before', 'fixed', 'oracle'])
        for path in sorted(Path('weights').glob('*.safetensors')):
            model, seed = path.stem.split('-s')
            shifts = {(d, m): calibrate(p, y) for d, _, m, p, y in forecast(path, calibration)}
            for domain, ids, mode, p, y in forecast(path, held):
                dy, dx = shifts[domain, mode]
                for i, costs in enumerate(errors(p, y)):
                    writer.writerow([model, seed, domain, mode, ids[i//2], i%2,
                                     (int(dy)-48)/4, (int(dx)-48)/4, costs[48, 48], costs[dy, dx], costs.min()])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path(sys.argv[1]))
