"""Score one observation per family, including the response to a change in command."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from fit_readouts import fields, gradient
from jepa import JEPA


def measurements(predicted, magnitude, density):
    def relative(x, y):
        e = (x-y).norm(dim=(1, 2))/y.norm(dim=(1, 2))
        return e.reshape(-1, 2).mean(1)

    a, b = [(x[::2]-x[1::2])/2 for x in (predicted, density)]
    energy = density.square().sum((1, 2)).reshape(-1, 2).mean(1)
    return dict(density=relative(predicted, density), magnitude=relative(magnitude, gradient(density)),
                response=(a-b).square().sum((1, 2))/energy, gain=(a*b).sum((1, 2))/b.square().sum((1, 2)))


@torch.no_grad()
def score(data, weights, subject, benchmark, out):
    out.mkdir(exist_ok=True)
    state = load_file(weights)
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    arrays, values = {}, []
    with np.load(data) as panel:
        ids = arrays['ids'] = panel['ids']
        if any(set(ids).intersection(state[k].tolist()) for k in ('families', 'calibration')):
            raise ValueError('Test family seen before evaluation.')
        for domain in ('ordinary', 'sharp'):
            features, density = fields(model, panel, domain)
            x = features.movedim(1, -1).double()
            predicted, magnitude = [x@state[k]+state[k+'_bias'] for k in ('density', 'magnitude')]
            arrays[domain+'_density'] = predicted.numpy()
            arrays[domain+'_magnitude'] = magnitude.numpy()
            for metric, results in measurements(predicted, magnitude, density).items():
                for case, value in zip(ids, results, strict=True):
                    values.append(dict(case=f'scene-{case}', metric=domain+'_'+metric, value=value.item()))
    report = dict(format='tuldok_results_v1', subject=subject, benchmark=benchmark, commit='',
                  produced=date.today().isoformat(), values=values)
    (out/'results.json').write_text(json.dumps(report, allow_nan=False))
    np.savez(out/'fields.npz', **arrays)


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    score(*sys.argv[1:5], Path(sys.argv[5]))
