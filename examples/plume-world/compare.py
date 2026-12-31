"""Export a synchronized offline comparison of both rules and the held-out simulator fields."""
import argparse
import base64
import json
from pathlib import Path

import numpy as np
import torch

from tuldok_project import v1
from verify import fields, load, products, read, require, setup
from transport import DIRECTIONS
from endpoint_error import endpoint_trace


def pack(array):
    require(np.isfinite(array).all(), 'Refusing non-finite fields.')
    return base64.b64encode(array.astype('<f4').tobytes()).decode('ascii')


def source_balance(density, weights, scatter):
    """Reindex the five incoming weights by source, then debit its original density."""
    stay, *moves = weights.double().unbind(-1)
    total = stay
    for weight, (shift, axis) in zip(moves, DIRECTIONS, strict=True):
        total = total + (weight if scatter else weight.roll(-shift, axis))
    return (total - 1) * density


@torch.inference_mode()
def mass_trace(model, forecast, actions):
    """Account for each transition using its actual input and check against the saved output."""
    require(forecast.shape == (len(forecast), 2, 49, 24, 24) and actions.shape == forecast[:, :, 1:].shape + (2,),
            'Expected complete forecast and command sequences.')
    frames = torch.from_numpy(forecast).flatten(0, 1)
    commands = torch.from_numpy(actions).flatten(0, 1)
    mass = frames.double().sum((-2, -1))
    initial = mass[:, :1]
    require(torch.isfinite(mass).all() and (initial > 0).all(), 'Expected positive initial mass and finite fields.')
    balances, captured = [], []

    def capture(net, inputs, logits):
        captured.append(logits.float().softmax(-1))

    with model.net.register_forward_hook(capture):
        for k, action in enumerate(commands.unbind(1)):
            source = frames[:, k]
            predicted = model(source, action)
            require((predicted - frames[:, k+1]).abs().max() < 1e-5,
                    f'Model replay differs from the saved forecast at step {k+1}.')
            balances.append(source_balance(source, captured.pop(), model.scatter).float())
    fields = torch.stack(balances, 1)
    residual = fields.double().sum((-2, -1)) - mass.diff(dim=1)
    require((residual.abs() < 1e-6 * initial).all() and (residual.cumsum(1).abs() < 1e-5 * initial).all(),
            'Source balances do not account for the observed mass changes.')
    return fields.numpy().reshape(forecast[:, :, 1:].shape)


def peak_cells(reference, forecast, actions):
    """Export only the local command at each step's largest absolute error."""
    delta = np.subtract(forecast[:, 1:], reference[:, 1:], dtype=np.float64)
    return peak_commands(delta, actions)


def peak_commands(delta, actions):
    require(delta.shape == (2, 48, 24, 24) and actions.shape == delta.shape + (2,),
            'Expected two 48-step forecasts with x and y controls.')
    indices = np.abs(delta).reshape(2, 48, -1).argmax(axis=-1)
    y, x = np.divmod(indices, 24)
    u, v = actions[np.arange(2)[:, None], np.arange(48), y, x].transpose(2, 0, 1)
    return np.stack((x, y, u, v), axis=-1).tolist()


def scene_data(scene, reference, forecasts, actions, balances=None, contributions=None):
    # Commands enter at step 1. A swapped branch or shifted time axis would
    # associate the correct error with the wrong control.
    _, expected = setup(scene)
    require(actions.shape == expected.shape and np.array_equal(actions, expected.astype('f4')),
            'Test commands do not match this scene.')
    require(reference[0, 0].sum(dtype=np.float64) > 0, 'Expected positive initial mass.')
    data = dict(id=scene, arrays=[pack(a) for a in (reference, *forecasts)],
                peaks=[peak_cells(reference, forecast, actions) for forecast in forecasts])
    if balances is not None:
        require(len(forecasts) == len(balances), 'Expected a source balance for each model.')
        data['balances'] = [dict(field=pack(b), peaks=peak_commands(b, actions)) for b in balances]
    if contributions is not None:
        data['contributions'] = contributions
    return data


def compare(root, destination, seed, scene=None, *, mass_budget=False, error_budget=False):
    project = root / 'project'
    report = v1.matrix(project, read(root / 'design.json'), finalist='scatter', report=True)
    require(report['complete'] and seed in report['seeds'], 'Choose a completed test pair and a training seed.')
    with v1.Project(project) as client:
        paths, dataset = products(client)
    with np.load(dataset / 'test.npz') as data:
        ids, real, actions = data['ids'], data['frames'], data['actions']
    runs, outputs, budgets, contributions = {}, [], [], []
    for rule in ('gather', 'scatter'):
        name = f'plume-{rule}-s{seed}'
        run = report['runs'][name]
        runs[rule] = dict(fit=report['fits'][name]['run'], evaluation=run)
        path = paths[run]
        np.testing.assert_array_equal(real[:, :, 1:], fields(path, 'reference', len(ids)))
        with np.load(path / 'curves.npz') as curves:
            np.testing.assert_array_equal(ids, curves['ids'])
        predicted = fields(path, 'predicted', len(ids))
        np.testing.assert_array_equal(predicted[:, 0, :8], predicted[:, 1, :8])
        outputs.append(np.concatenate([real[:, :, :1], predicted], axis=2))
        if mass_budget or error_budget:
            model = load(paths[runs[rule]['fit']] / 'model.safetensors')
            require(model.scatter == (rule == 'scatter'), 'The model rule differs from the selected fit.')
            if mass_budget:
                budgets.append(mass_trace(model, outputs[-1], actions))
            if error_budget:
                contributions.append(endpoint_trace(model, real, outputs[-1], actions))
    require(len(actions) == len(ids), 'Missing test commands.')
    scenes = [scene_data(int(i), real[k], [a[k] for a in outputs], actions[k],
                         [b[k] for b in budgets] if mass_budget else None,
                         [c[k] for c in contributions] if error_budget else None)
              for k, i in enumerate(ids) if scene is None or int(i) == scene]
    require(scenes, 'Choose a scene ID from the test split.')
    payload = dict(seed=seed, scenes=scenes, runs=runs, matrix=report['matrix'])
    write_viewer(destination, payload)


def write_viewer(destination, payload):
    template = Path(__file__).with_name('viewer.html').read_text()
    with destination.open('x', encoding='utf-8') as f:
        f.write(template.replace('__PLUME_DATA__', json.dumps(payload, allow_nan=False).replace('<', r'\u003c')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--seed', type=int, default=17)
    parser.add_argument('--scene', type=int)
    parser.add_argument('--mass-budget', action='store_true', help='trace source contributions on CPU')
    parser.add_argument('--error-budget', action='store_true', help='explain final error by forecast step on CPU')
    args = parser.parse_args()
    compare(args.root, args.destination, args.seed, args.scene, mass_budget=args.mass_budget, error_budget=args.error_budget)
