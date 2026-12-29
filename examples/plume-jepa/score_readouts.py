"""Measure the paired change per future before aggregating across scenes."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from fit_readouts import fields, gradient
from jepa import JEPA


def score(data, weights, subject, benchmark, out):
    out.mkdir(exist_ok=True)
    state = load_file(weights)
    model = JEPA(16).eval().requires_grad_(False)
    model.load_state_dict({key: state[key] for key in model.state_dict()})
    values, arrays = [], {}
    with np.load(data) as panel:
        ids = arrays['ids'] = panel['ids']
        if set(state['calibration'].tolist()).intersection(ids):
            raise ValueError('A calibration family reached the test panel.')
        for domain in ('ordinary', 'sharp'):
            features, density = fields(model, panel, domain)
            features = features.movedim(1, -1).double()
            truth = gradient(density)
            arrays[domain+'_truth'] = truth.numpy()
            errors = {}
            for method in ('magnitude', 'density'):
                prediction = features @ state[method] + state[method+'_bias']
                if method == 'density':
                    prediction = gradient(prediction)
                arrays[domain+'_'+method] = prediction.numpy()
                errors[method] = (prediction-truth).norm(dim=(-2, -1))/truth.norm(dim=(-2, -1))
            errors['change'] = errors['density'] - errors['magnitude']
            for method, error in errors.items():
                metric = domain+'_change' if method == 'change' else domain
                for scene, branches in zip(ids, error.reshape(-1, 2), strict=True):
                    for future, number in zip(('continue', 'turn'), branches, strict=True):
                        values.append(dict(case=f'scene-{scene}', metric=metric, value=number.item(),
                                           group=dict(method=method, future=future)))
    result = dict(format='tuldok_results_v1', subject=subject, benchmark=benchmark, commit='',
                  produced=date.today().isoformat(), values=values)
    (out/'results.json').write_text(json.dumps(result, allow_nan=False))
    np.savez_compressed(out/'fields.npz', **arrays)


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    score(*sys.argv[1:5], Path(sys.argv[5]))
