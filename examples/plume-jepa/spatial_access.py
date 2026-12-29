"""W23. Intervene on the inputs of the gradient readout, using verified frozen plume models."""
import argparse
import json
from pathlib import Path
import statistics

import numpy as np
from safetensors.torch import load_file
import torch

from verify import JEPA, products, require

COHORTS = {'six': (71, 83, 97, 109, 127, 139), 'twelve': (203, 211, 223, 227, 233, 239, 251, 263, 269, 277, 281, 293)}
WIDTHS = ('ordinary', 'sharp')


def differences(x):
    return [(np.roll(x, -1, axis) - np.roll(x, 1, axis))/2 for axis in (2, 1)]


def design(x, method):
    if method == 'center':
        return x, x
    if method in ('aligned', 'crossed'):
        dx, dy = differences(x)
        return (dx, dy) if method == 'aligned' else (dy, dx)
    if method == 'neighbors':
        around = [np.roll(x, offset, axis) for axis in (1, 2) for offset in (-1, 1)]
        joint = np.concatenate([x, *around], axis=-1)
        return joint, joint
    raise ValueError(method)


def fit(x, y, penalty):
    a = x.reshape(-1, x.shape[-1])
    b = y.reshape(-1)
    xm, ym = a.mean(0), b.mean()
    a = a - xm
    slope = np.linalg.solve(a.T @ a + penalty*np.eye(a.shape[1]), a.T @ (b-ym))
    return slope, ym - xm @ slope


def features(model, panel, width):
    frames = panel[width].reshape(-1, 2, 24, 24)
    actions = panel['actions'].reshape(-1, 8, 24, 24, 2)
    features = model(torch.from_numpy(frames[:, 0]), torch.from_numpy(actions), True)
    return features.permute(0, 2, 3, 1).numpy().astype('f8'), frames[:, 1].astype('f8')


def relative(pred, truth):
    errors = np.linalg.norm(pred-truth, axis=(1, 2))/np.linalg.norm(truth, axis=(1, 2))
    require(np.isfinite(errors).all(), 'Nonfinite error.')
    return errors.reshape(-1, 2)


def subject_scores(state, original, calibration, panel):
    np.testing.assert_array_equal(calibration['ids'], state['calibration'].numpy())
    np.testing.assert_array_equal(panel['ids'], original['ids'])
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    train, y = features(model, calibration, 'ordinary')
    targets = differences(y)
    probes = {}
    for method in ('center', 'aligned', 'crossed', 'neighbors'):
        inputs = design(train, method)
        for penalty in ([0.01, 0.0001, 1.] if method in ('center', 'aligned') else [0.01]):
            key = method if penalty == 0.01 else f'{method}_{penalty:g}'
            probes[key] = [fit(x, target, penalty) for x, target in zip(inputs, targets, strict=True)]
    result = {}
    for width in WIDTHS:
        x, density = features(model, panel, width)
        truth = np.hypot(*differences(density))
        rho = x @ state['density'].numpy() + state['density_bias'].item()
        scalar = x @ state['magnitude'].numpy() + state['magnitude_bias'].item()
        fields = dict(magnitude=scalar, density=np.hypot(*differences(rho)))
        for name, values in [('truth', truth), *fields.items()]:
            np.testing.assert_allclose(original[width+'_'+name], values, rtol=1e-8, atol=1e-8, equal_nan=False)
        for key, params in probes.items():
            inputs = design(x, key.split('_')[0])
            fields[key] = np.hypot(*(z @ w+b for z, (w, b) in zip(inputs, params, strict=True)))
        scores = {name: relative(pred, truth) for name, pred in fields.items()}
        scores['density_itself'] = relative(rho, density)
        result[width] = scores
    return result


@torch.no_grad()
def analyse(directory, cohort, save_cases=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    six = cohort == 'six'
    data = runs['datasets/panel' if six else 'datasets/plumes', '']
    seeds = COHORTS[cohort]
    cases = {}
    with (np.load(data/('train.npz' if six else 'validation.npz')) as calibration,
          np.load(data/'test.npz') as panel):
        start = 4_000_000 if six else 7_000_000
        np.testing.assert_array_equal(calibration['ids'], np.arange(start, start+32))
        np.testing.assert_array_equal(panel['ids'], np.arange(start+1_000_000, start+1_000_064))
        for seed in seeds:
            for arm in ('direct', 'jepa'):
                name = f'{arm}-s{seed}'
                state = load_file(runs['recipes/'+name, '']/'probe.safetensors')
                benchmark, = [path for (ref, subject), path in runs.items()
                              if ref.startswith('benchmarks/') and name == subject]
                with np.load(benchmark/'fields.npz') as original:
                    scores = subject_scores(state, original, calibration, panel)
                for width, rows in scores.items():
                    for method, errors in rows.items():
                        cases[f'{width}/{method}/{name}'] = errors
        if save_cases:
            with save_cases.open('xb') as f:
                np.savez_compressed(f, ids=panel['ids'], **cases)
    results = dict(seeds=seeds)
    for width in WIDTHS:
        table = {}
        for method in scores[width]:
            arms = [[float(cases[f'{width}/{method}/{arm}-s{s}'].mean(axis=1).mean()) for s in seeds]
                    for arm in ('direct', 'jepa')]
            gaps = [j-d for d, j in zip(*arms, strict=True)]
            table[method] = dict(direct=statistics.mean(arms[0]), jepa=statistics.mean(arms[1]),
                                 gap=statistics.mean(gaps), paired_gaps=gaps)
        results[width] = table
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', choices=COHORTS)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('--save-cases', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyse(args.outputs, args.cohort, args.save_cases), indent=2, allow_nan=False))
