"""Fit two linear readouts of the same frozen predictor on calibration families."""
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import save_file
import torch

from jepa import WARMUP, readout, train_backbone


def gradient(field):
    dx, dy = [(field.roll(-1, i) - field.roll(1, i))/2 for i in (-1, -2)]
    return torch.hypot(dx, dy)


def fields(model, panel, domain):
    frames = torch.from_numpy(panel[domain]).flatten(0, 1)
    commands = torch.from_numpy(panel['actions']).flatten(0, 1)
    return model(frames[:, 0], commands, True), frames[:, 1].double()


def fit(data, calibration, settings, out, *, observe=None):
    out.mkdir(exist_ok=True)
    cfg = json.loads(settings.read_bytes())
    if 'updates' in cfg:
        cfg['steps'] = cfg['updates'][cfg['objective']] - WARMUP
    model, _, report = train_backbone(data, cfg, out, observe=observe)
    state = model.state_dict()
    with np.load(calibration) as panel:
        features, density = fields(model, panel, 'ordinary')
        state['calibration'] = torch.from_numpy(panel['ids'])
    for name, target in [('density', density), ('magnitude', gradient(density))]:
        state[name], state[name+'_bias'] = readout(features, target)
    save_file(state, out/'probe.safetensors')
    (out/'fit.json').write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    fit(*map(Path, sys.argv[1:]))
