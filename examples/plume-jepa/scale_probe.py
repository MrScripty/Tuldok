"""Refit affine readouts with optional input and output scaling using only the observed frame."""
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import save_file
import torch

from fit_readouts import gradient
from jepa import readout, train_backbone

MODES = ('raw', 'input', 'target', 'both')


def scales(observed, mode):
    if mode not in MODES:
        raise ValueError('Unknown scale transformation.')
    mass = observed.double().sum((-2, -1), keepdim=True)
    if not (torch.isfinite(mass) & (mass > 0)).all():
        raise ValueError('Observed frame requires positive finite mass.')
    factor = 64/mass
    one = torch.ones_like(factor)
    return (factor if mode in ('input', 'both') else one, factor if mode in ('target', 'both') else one)


def transform(model, observed, commands, mode):
    inputs, targets = scales(observed, mode)
    features = model((observed*inputs).float(), commands, True)
    return features, targets


def fit(data, calibration, settings, out):
    out.mkdir(exist_ok=True)
    cfg = json.loads(settings.read_bytes())
    model, _, report = train_backbone(data, cfg, out)
    (out/'fit.json').write_text(json.dumps(report, allow_nan=False))
    with np.load(calibration) as panel:
        frames = torch.from_numpy(panel['ordinary']).flatten(0, 1)
        commands = torch.from_numpy(panel['actions']).flatten(0, 1)
        ids = torch.from_numpy(panel['ids'])
    truth = frames[:, 1].double()
    for mode in MODES:
        features, factor = transform(model, frames[:, 0], commands, mode)
        state = dict(model.state_dict(), calibration=ids, mode=torch.tensor(MODES.index(mode)))
        for name, y in [('field', truth), ('magnitude', gradient(truth))]:
            state[name], state[name+'_bias'] = readout(features, y*factor)
        save_file(state, out/f'{mode}.safetensors')


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    fit(*map(Path, sys.argv[1:]))
