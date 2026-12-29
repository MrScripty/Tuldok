"""Score three predictions and the additive shares of each relative L2 error."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from fit_readouts import gradient
from jepa import JEPA
from scale_probe import MODES, transform


def components(prediction, truth):
    x = truth.flatten(1)
    e = (prediction-truth).flatten(1)
    centered = x-x.mean(1, keepdim=True)
    offset = e.mean(1, keepdim=True).expand_as(e)
    energy = centered.square().sum(1, keepdim=True)
    if (energy <= 0).any():
        raise ValueError('Contrast needs nonconstant targets.')
    contrast = centered*(e*centered).sum(1, keepdim=True)/energy
    residual = e-offset-contrast
    denom = x.norm(dim=1)*e.norm(dim=1)
    denom = torch.where(denom == 0, 1., denom)
    result = {'': e.norm(dim=1)/x.norm(dim=1)}
    for name, part in [('_offset', offset), ('_contrast', contrast), ('_residual', residual)]:
        result[name] = part.square().sum(1)/denom
    return result


@torch.no_grad()
def score(data, path, subject, benchmark, out):
    out.mkdir(exist_ok=True)
    state = load_file(path)
    mode = MODES[state['mode'].item()]
    if subject.split('-')[0] != mode:
        raise ValueError('Subject and recorded scale mode differ.')
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    values, arrays = [], {}
    with np.load(data) as panel:
        ids = arrays['ids'] = panel['ids']
        if set(state['calibration'].tolist()).intersection(ids):
            raise ValueError('Calibration overlaps test.')
        commands = torch.from_numpy(panel['actions']).flatten(0, 1)
        for domain in ('ordinary', 'sharp'):
            frames = torch.from_numpy(panel[domain]).flatten(0, 1)
            features, factor = transform(model, frames[:, 0], commands, mode)
            features = features.movedim(1, -1).double()
            truth = frames[:, 1].double()
            front = gradient(truth)
            pred = {k: (features @ state[k]+state[k+'_bias'])/factor for k in ('field', 'magnitude')}
            pred['derived'] = gradient(pred['field'])
            for name, y in pred.items():
                metric = domain+'_'+name
                arrays[metric] = y.numpy()
                for suffix, errors in components(y, truth if name == 'field' else front).items():
                    for scene, pair in zip(ids, errors.reshape(-1, 2), strict=True):
                        for future, value in zip(('continue', 'turn'), pair, strict=True):
                            values.append(dict(case=f'scene-{scene}', metric=metric+suffix, value=value.item(),
                                               group=dict(future=future)))
    result = dict(format='tuldok_results_v1', subject=subject, benchmark=benchmark, commit='',
                  produced=date.today().isoformat(), values=values)
    (out/'results.json').write_text(json.dumps(result, allow_nan=False))
    np.savez(out/'fields.npz', **arrays)


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    score(*sys.argv[1:5], Path(sys.argv[5]))
