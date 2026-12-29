"""Fit both raw and mass-scaled density probes on the same frozen network."""
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file, save_file
import torch

from fit_readouts import fit
from jepa import JEPA, readout


def network(state):
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    return model.requires_grad_(False)


def scale(observed):
    return 64/observed.double().sum((1, 2), keepdim=True)


def features(model, observed, commands, factor=1.):
    return model((observed*factor).float(), commands, True)


def train(data, calibration, settings, out):
    fit(data, calibration, settings, out)
    weights = out/'probe.safetensors'
    state = {key: value.clone() for key, value in load_file(weights).items()}
    model = network(state)
    with np.load(calibration) as panel:
        observed, truth = torch.from_numpy(panel['ordinary']).flatten(0, 1).unbind(1)
        commands = torch.from_numpy(panel['actions']).flatten(0, 1)
    factor = scale(observed)
    x = features(model, observed, commands, factor)
    state['scaled'], state['scaled_bias'] = readout(x, truth.double()*factor)
    # Do not overwrite a memory-mapped SafeTensors input in place.
    save_file(state, out/'probes.safetensors')
    weights.unlink()


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train(*map(Path, sys.argv[1:]))
