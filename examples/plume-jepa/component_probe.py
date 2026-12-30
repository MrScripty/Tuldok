"""Evaluate four readouts of one frozen plume predictor without updating its weights."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from fit_readouts import fields
from jepa import JEPA, readout
from simulate import check, FORK, simulate


def new_panel(history, profile, out):
    out.mkdir(exist_ok=True)
    start, count = {'quick': (13_000_000, 4), 'full': (12_000_000, 96)}[profile]
    ids = np.arange(start, start + count)
    prior = json.loads(history.read_bytes())
    used = {int(i) for split in prior.values() for i in split}
    hashes = {digest for split in prior.values() for digest in split.values()}
    if used.intersection(ids):
        raise ValueError('A new test family occurs in the parent study.')
    panel, scenes = dict(ids=ids), {}
    for width, scale in [('ordinary', 1.0), ('sharp', 0.5)]:
        frames, actions = simulate(ids, width_scale=scale)
        seen = {}
        check(ids, frames, actions, seen)
        if hashes.intersection(seen.values()):
            raise ValueError('The new panel repeats an initial field.')
        hashes.update(seen.values())
        scenes[width] = seen
        panel[width] = frames[:, :, [FORK, FORK+8]]
        commands = actions[:, :, FORK:FORK+8]
        if not np.array_equal(commands, panel.setdefault('actions', commands)):
            raise ValueError('Pair both widths with the same commands.')
    np.savez(out/'test.npz', **panel)
    (out/'scenes.json').write_text(json.dumps(scenes, indent=2))


def differences(x):
    return [(x.roll(-1, d) - x.roll(1, d))/2 for d in (-1, -2)]


@torch.no_grad()
def evaluate(data, calibration, weights, subject, benchmark, out, *, score_field=False):
    out.mkdir(exist_ok=True)
    state = load_file(weights)
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    with np.load(calibration) as panel:
        if not np.array_equal(panel['ids'], state['calibration'].numpy()):
            raise ValueError('The calibration panel differs from the fitted probe.')
        features, target = fields(model, panel, 'ordinary')
    axes = dict(zip(('dx', 'dy'), differences(target), strict=True))
    arrays, values = {}, []
    for name, component in axes.items():
        coef, bias = readout(features, component)
        arrays[name], arrays[name+'_bias'] = coef.numpy(), bias.numpy()
        state[name], state[name+'_bias'] = coef, bias
    with np.load(data) as panel:
        ids = arrays['ids'] = panel['ids']
        if set(ids).intersection(state['calibration'].tolist()):
            raise ValueError('Calibration and test sets overlap.')
        for width in ('ordinary', 'sharp'):
            features, density = fields(model, panel, width)
            x = features.movedim(1, -1).double()
            truth = torch.hypot(*differences(density))
            arrays[width+'_truth'] = truth.numpy()
            outputs = {k: x @ state[k] + state[k+'_bias'] for k in ('magnitude', 'density', 'dx', 'dy')}
            predictions = dict(raw=outputs['magnitude'], clipped=outputs['magnitude'].clamp_min(0),
                               components=torch.hypot(outputs['dx'], outputs['dy']),
                               density=torch.hypot(*differences(outputs['density'])))
            if score_field:
                predictions['field'] = outputs['density']
                del predictions['clipped']
            for method, prediction in predictions.items():
                metric = width+'_'+method
                arrays[metric] = prediction.numpy()
                reference = density if method == 'field' else truth
                errors = (reference-prediction).norm(dim=(-2, -1)) / reference.norm(dim=(-2, -1))
                for scene, pair in zip(ids, errors.reshape(-1, 2), strict=True):
                    for future, value in zip(('continue', 'turn'), pair, strict=True):
                        values.append(dict(case=f'scene-{scene}', group=dict(future=future),
                                           metric=metric, value=value.item()))
    result = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                  commit='', produced=date.today().isoformat(), values=values)
    (out/'results.json').write_text(json.dumps(result, allow_nan=False))
    np.savez_compressed(out/'fields.npz', **arrays)


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if sys.argv[1] == 'panel':
        new_panel(Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))
    elif sys.argv[1] in ('score', 'teacher'):
        evaluate(*sys.argv[2:7], Path(sys.argv[7]), score_field=sys.argv[1] == 'teacher')
    else:
        raise SystemExit('Choose panel or score.')
