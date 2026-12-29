"""Check a saved readout study without a database or an execution of project code."""
import argparse
import json
from pathlib import Path
import statistics

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project.uncertainty import paired_t_margin
from verify import products, read, require
from jepa import JEPA
from prepare_readouts import SEEDS
from simulate import simulate


def gradient(field):
    a = np.pad(field, ((0, 0), (1, 1), (1, 1)), mode='wrap')
    return np.hypot(a[:, 2:, 1:-1]-a[:, :-2, 1:-1], a[:, 1:-1, 2:]-a[:, 1:-1, :-2])/2


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=1e-9, rtol=1e-9, equal_nan=False)


def check_training(folder, quick):
    ids = range(9000000, 9000004) if quick else range(6000000, 6000096)
    frames, actions = simulate(ids)
    with np.load(folder/'train.npz') as saved:
        np.testing.assert_array_equal(ids, saved['ids'])
        np.testing.assert_array_equal(frames, saved['frames'])
        np.testing.assert_array_equal(actions, saved['actions'])
    scenes = read(folder/'scenes.json')
    hashes = [digest for group in scenes.values() for digest in group.values()]
    require(len(hashes) == len(set(hashes)) == (14 if quick else 256), 'Repeated or missing initial states.')


def panel(folder, split, ids, domain):
    frames, commands = simulate(ids, 0.5 if domain == 'sharp' else 1.)
    with np.load(folder/(split+'.npz')) as saved:
        np.testing.assert_array_equal(ids, saved['ids'])
        np.testing.assert_array_equal(frames[:, :, [8, 16]], saved[domain])
        np.testing.assert_array_equal(commands[:, :, 8:16], saved['actions'])
    x = torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24))
    u = torch.from_numpy(commands[:, :, 8:16].reshape(-1, 8, 24, 24, 2))
    return x, u, frames[:, :, 16].reshape(-1, 24, 24).astype('f8')


def check_model(recipe, output, calibration, cases, train_ids, test_ids):
    state = load_file(recipe/'probe.safetensors')
    np.testing.assert_array_equal(state['calibration'].numpy(), train_ids)
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    x, u, density = calibration
    features = model(x, u, True).movedim(1, -1).numpy().reshape(-1, 16).astype('f8')
    # Independently solve ridge by adding 16 observations. Leave the intercept free.
    design = np.vstack([np.column_stack([features, np.ones(len(features))]), .1*np.eye(16, 17)])
    weights = {}
    for name, target in [('density', density), ('magnitude', gradient(density))]:
        w = np.linalg.lstsq(design, np.r_[target.ravel(), np.zeros(16)], rcond=None)[0]
        close(w[:-1], state[name].numpy())
        close(w[-1], state[name+'_bias'].item())
        weights[name] = w
    expected, summary = {}, {}
    with np.load(output/'fields.npz') as saved:
        np.testing.assert_array_equal(test_ids, saved['ids'])
        for domain, (x, u, density) in cases.items():
            truth = gradient(density)
            close(truth, saved[domain+'_truth'])
            features = model(x, u, True).movedim(1, -1).numpy().astype('f8')
            errors = {}
            for name, w in weights.items():
                pred = features @ w[:-1] + w[-1]
                if name == 'density':
                    pred = gradient(pred)
                close(pred, saved[domain+'_'+name])
                errors[name] = np.sqrt(((pred-truth)**2).sum((1, 2))/(truth**2).sum((1, 2)))
            errors['change'] = errors['density'] - errors['magnitude']
            summary[domain] = {k: float(v.mean()) for k, v in errors.items()}
            for name, values in errors.items():
                metric = domain+'_change' if name == 'change' else domain
                for scene, pair in zip(test_ids, values.reshape(-1, 2), strict=True):
                    for future, value in zip(('continue', 'turn'), pair, strict=True):
                        expected[f'scene-{scene}', metric, name, future] = value
    for row in read(output/'results.json')['values']:
        close(row['value'], expected.pop((row['case'], row['metric'], row['group']['method'], row['group']['future'])))
    require(not expected, 'Missing observations.')
    return summary


@torch.no_grad()
def verify(directory, quick):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    seeds = (307, 311) if quick else SEEDS
    require(len(runs) == 1 + 4*len(seeds), 'Choose a complete export of the requested profile.')
    data = runs['datasets/plumes', '']
    check_training(data, quick)
    calibration_ids = range(10000000, 10000002) if quick else range(7000000, 7000032)
    tests = range(11000000, 11000004) if quick else range(8000000, 8000064)
    calibration = panel(data, 'validation', calibration_ids, 'ordinary')
    cases = {k: panel(data, 'test', tests, k) for k in ('ordinary', 'sharp')}
    pairs = []
    for seed in seeds:
        row, draws = dict(seed=seed), set()
        for arm, steps, cost in [('direct', 698, 202604544), ('jepa', 687, 205848576)]:
            name = f'{arm}-s{seed}'
            recipe = runs['recipes/'+name, '']
            fit = read(recipe/'fit.json')
            require(fit['config']['seed'] == seed and fit['config']['objective'] == arm, 'Wrong recipe settings.')
            require(fit['steps'] == (8 if quick else steps) and fit['flops_per_step'] == cost, 'Wrong training work.')
            draws.add((fit['initial_sha256'], fit['prefix_sha256']))
            if arm == 'jepa':
                require(fit['prefix_sha256'] == fit['windows_sha256'], 'Incomplete sampled prefix.')
            row[arm] = check_model(recipe, runs['benchmarks/test', name], calibration, cases, calibration_ids, tests)
        require(len(draws) == 1, 'Backbones or sampled windows differ.')
        pairs.append(row)
    result = dict(quick=quick, pairs=pairs)
    if not quick:
        for domain in cases:
            means = {arm: {key: statistics.mean(r[arm][domain][key] for r in pairs)
                           for key in ('density', 'magnitude')} for arm in ('direct', 'jepa')}
            values = [r['jepa'][domain]['change']-r['direct'][domain]['change'] for r in pairs]
            mean = statistics.mean(values)
            margin = paired_t_margin(statistics.stdev(values)/len(values)**.5, len(values))
            result[domain] = dict(means=means, mean=mean, low=mean-margin, high=mean+margin)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('products', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    print(json.dumps(verify(args.products, args.quick), allow_nan=False, indent=2))
