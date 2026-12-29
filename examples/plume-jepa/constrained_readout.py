"""Train once and evaluate alternative physical corrections on one frozen state."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file, save_file
import torch

from fit_readouts import fit, gradient
from jepa import JEPA, readout

MODES = ('raw', 'positive', 'mass', 'joint', 'scaled')
DOMAINS = ('ordinary', 'sharp', 'sink')
METRICS = ('density', 'front', 'learned')


def project(predicted, observed, method):
    if method == 'raw':
        return predicted
    if method == 'positive':
        return predicted.clamp_min(0)
    total = observed.double().flatten(1).sum(1, keepdim=True)
    if not (torch.isfinite(total) & (total > 0)).all():
        raise ValueError('Need positive finite mass in the observed frame.')
    pixels = predicted.flatten(1)
    if method == 'mass':
        shift = (pixels.sum(1, keepdim=True)-total)/pixels.size(1)
        return (pixels-shift).reshape_as(predicted)
    if method != 'joint':
        raise ValueError('Unknown physical correction.')
    # Project onto the simplex by locating the active set of positive pixels.
    descending = pixels.sort(dim=1, descending=True).values
    level = (descending.cumsum(1)-total)/torch.arange(1, pixels.size(1)+1)
    count = (descending > level).sum(1, keepdim=True)
    return (pixels-level.gather(1, count-1)).clamp_min(0).reshape_as(predicted)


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


def predict(model, state, observed, commands, method):
    raw = features(model, observed, commands).movedim(1, -1).double()
    learned = raw @ state['magnitude'] + state['magnitude_bias']
    if method == 'scaled':
        factor = scale(observed)
        x = features(model, observed, commands, factor).movedim(1, -1).double()
        field = (x @ state['scaled'] + state['scaled_bias'])/factor
    else:
        field = project(raw @ state['density'] + state['density_bias'], observed, method)
    return field, gradient(field), learned


@torch.no_grad()
def score(data, argument, subject, benchmark, out):
    method, _, path = argument.partition(':')
    if method not in MODES or not subject.startswith(method+'-'):
        raise ValueError('Check the correction and subject.')
    out.mkdir(exist_ok=True)
    state = load_file(path)
    model = network(state)
    values = []
    with np.load(data) as panel:
        ids = panel['ids']
        if set(state['calibration'].tolist()).intersection(ids):
            raise ValueError('Calibration overlaps evaluation.')
        arrays = dict(ids=ids)
        commands = torch.from_numpy(panel['actions']).flatten(0, 1)
        for domain in DOMAINS:
            observed, truth = torch.from_numpy(panel[domain]).flatten(0, 1).unbind(1)
            predictions = predict(model, state, observed, commands, method)
            arrays[domain] = predictions[0].numpy()
            truth = truth.double()
            front = gradient(truth)
            for target, pred, y in zip(METRICS, predictions, (truth, front, front), strict=True):
                errors = (pred-y).norm(dim=(1, 2))/y.norm(dim=(1, 2))
                for scene, pair in zip(ids, errors.reshape(-1, 2), strict=True):
                    for future, value in zip(('continue', 'turn'), pair, strict=True):
                        values.append(dict(case=f'scene-{scene}', metric=domain+'_'+target, value=value.item(),
                                           group=dict(future=future)))
    result = dict(format='tuldok_results_v1', subject=subject, benchmark=benchmark, commit='',
                  produced=date.today().isoformat(), values=values)
    (out/'results.json').write_text(json.dumps(result, allow_nan=False))
    np.savez(out/'fields.npz', **arrays)


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if sys.argv[1] == 'train':
        train(*map(Path, sys.argv[2:]))
    elif sys.argv[1] == 'score':
        score(*sys.argv[2:6], Path(sys.argv[6]))
    else:
        raise ValueError('Choose train or score.')
