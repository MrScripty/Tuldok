"""Explore 192-step extrapolation on new scenes after the primary experiment."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import torch

from tuldok_project import v1
from verify import products, read, require

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from evaluate import load, relative  # noqa: E402
from simulate import setup, step  # noqa: E402
from transport import Transport  # noqa: E402


def experiment():
    ids = np.arange(120, 132)
    x, controls = map(np.stack, zip(*(setup(int(i)) for i in ids), strict=True))
    block = np.concatenate([controls[:, 0], controls[:, 1, ::-1]], axis=1)
    commands = np.concatenate([block, -block], axis=1).astype('f4')
    initial = x.astype('f4')
    real = []
    x = initial.astype('f8')
    for action in commands.transpose(1, 0, 2, 3, 4):
        x = step(x, action.astype('f8'))
        real.append(x)
    return ids, initial, commands, np.stack(real, axis=1)


def upwind(initial, commands):
    """Physics-informed comparison with fixed diffusion and no learned parameters."""
    x = initial.astype('f8')
    predictions = []
    for action in commands.transpose(1, 0, 2, 3, 4):
        u, v = np.moveaxis(action.astype('f8'), -1, 0)
        new = x * (1 - abs(u) - abs(v) - 4 * 0.030)
        for axis, speed in [(-1, u), (-2, v)]:
            for shift in (-1, 1):
                new += np.roll(x * (0.030 + np.maximum(shift * speed, 0)), shift, axis)
        x = new
        predictions.append(new)
    return np.stack(predictions, axis=1)


@torch.inference_mode()
def check(model, ids, initial, commands, real):
    a = model.rollout(torch.from_numpy(initial), torch.from_numpy(commands)).double().numpy()
    e = relative(a, real)
    drift = abs(a.sum(axis=(2, 3)) / initial.astype('f8').sum(axis=(1, 2))[:, None] - 1)
    worst = int(e[:, -1].argmax())
    return dict(error={k: float(e[:, k-1].mean()) for k in (48, 96, 144, 192)}, worst_scene=int(ids[worst]),
                worst_endpoint=float(e[worst, -1]), max_drift=float(drift.max()), minimum=float(a.min()))


def stress(root, example):
    project = root / 'project'
    report = v1.matrix(project, read(root / 'design.json'), finalist='scatter', report=True)
    require(report['complete'], 'Complete the primary experiment first.')
    with v1.Project(project) as client:
        paths, directory = products(client)
    data = experiment()
    ids, initial, commands, real = data
    used = read(directory / 'scenes.json')['splits']
    require(all(set(ids).isdisjoint(values) for values in used.values()), 'The stress panel overlaps the study.')
    result = dict(matrix=report['matrix'], scenes=ids.tolist(), trained={}, untrained={})
    with np.load(directory / 'test.npz') as test:
        frames = test['frames'].reshape(-1, 49, 24, 24)
        actions = test['actions'].reshape(-1, 48, 24, 24, 2)
    baseline = upwind(frames[:, 0], actions)
    long = relative(upwind(initial, commands), real)
    result['upwind'] = dict(diffusion=0.030, test_endpoint=float(relative(baseline[:, -1], frames[:, -1]).mean()),
                            stress_error={k: float(long[:, k-1].mean()) for k in (48, 96, 144, 192)})
    for name, fit in report['fits'].items():
        model = load(paths[fit['run']] / 'model.safetensors')
        result['trained'][name] = check(model, *data)
        cfg = read(project / 'recipes' / (name + '.json'))['run']['settings']
        torch.manual_seed(cfg['seed'])
        prior = Transport(cfg['width'], cfg['scatter']).eval()
        result['untrained'][name] = check(prior, *data)
    if example is not None:
        with example.open('xb') as stream:
            np.savez(stream, initial=initial[0], commands=commands[0])
    result['persistence'] = float(relative(initial, real[:, -1]).mean())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--example', type=Path, help='save commands for the first new scene')
    args = parser.parse_args()
    print(json.dumps(stress(args.root, args.example), allow_nan=False, indent=2))
