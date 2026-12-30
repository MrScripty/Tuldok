"""Score every frozen student on both panels with both sets of calibration coefficients."""
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from fit_readouts import fields, gradient
from jepa import JEPA, readout


def probes(model, calibration):
    features, density = fields(model, calibration, 'ordinary')
    dx, dy = [(density.roll(-1, d)-density.roll(1, d))/2 for d in (-1, -2)]
    return [readout(features, target) for target in (density, torch.hypot(dx, dy), dx, dy)]


def score(features, density, coef):
    x = features.movedim(1, -1).double()
    field, raw, dx, dy = [x @ w + b for w, b in coef]
    truth = gradient(density)
    errors = []
    for prediction, target in [(field, density), (raw, truth), (torch.hypot(dx, dy), truth), (gradient(field), truth)]:
        errors.append(((prediction-target).norm(dim=(-2, -1))/target.norm(dim=(-2, -1))).reshape(64, 2))
    return torch.stack(errors).numpy()


@torch.no_grad()
def cross(frozen, output):
    output.mkdir(exist_ok=True)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    seeds = json.loads((frozen/'seeds.json').read_bytes())
    labels = ('six', 'twelve')
    calibration, test = [], []
    for cohort in labels:
        for split, panels in [('validation', calibration), ('test', test)]:
            with np.load(frozen/f'{cohort}-{split}.npz') as data:
                panels.append(dict(data))
    arrays = dict(arms=['direct', 'jepa', 'radial', 'center'], metrics=['field', 'raw', 'components', 'density'])
    for cohort in labels:
        arrays[cohort+'_seeds'] = seeds[cohort]
        errors = arrays[cohort] = np.empty((len(seeds[cohort]), 4, 2, 2, 2, 4, 64, 2))
        for i, seed in enumerate(seeds[cohort]):
            for j, arm in enumerate(arrays['arms']):
                state = load_file(frozen/f'{arm}-s{seed}.safetensors')
                model = JEPA(16).eval()
                model.load_state_dict({name: state[name] for name in model.state_dict()})
                fits = [probes(model, panel) for panel in calibration]
                for t, panel in enumerate(test):
                    for w, width in enumerate(('ordinary', 'sharp')):
                        features, density = fields(model, panel, width)
                        for c, coef in enumerate(fits):
                            errors[i, j, c, t, w] = score(features, density, coef)
        if not np.isfinite(errors).all():
            raise ValueError('Expected finite errors throughout.')
    np.savez(output/'errors.npz', **arrays)


if __name__ == '__main__':
    cross(*map(Path, sys.argv[1:]))
