"""Reconstruct all readouts and forecasts offline using augmented least squares and projections."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from prepare_scale import FULL, SHORT
from verify import products, read, require
from verify_readouts import JEPA, close, gradient, panel, simulate

MODES = ('raw', 'input', 'target', 'both')


def design(model, frames, mode):
    observed, actions, density = frames
    values = observed.numpy().astype('f8')
    scale = 64/values.sum((1, 2), keepdims=True)
    if mode in ('both', 'input'):
        values *= scale
    prediction = model(torch.from_numpy(values.astype('f4')), actions, True)
    x = prediction.movedim(1, -1).numpy().reshape(-1, 16).astype('f8')
    y = np.column_stack([density.ravel(), gradient(density).ravel()])
    factors = np.repeat(scale.ravel(), density[0].size)[:, None] if mode in ('both', 'target') else np.ones((len(x), 1))
    return np.column_stack([x, np.ones(len(x))]), y, factors


def scores(prediction, truth):
    """Project the error onto orthonormal constant and centered truth directions."""
    x = truth.reshape(len(truth), -1)
    e = prediction.reshape(x.shape)-x
    axis = x-x.mean(1, keepdims=True)
    axis /= np.linalg.norm(axis, axis=1, keepdims=True)
    error, norm = [np.linalg.norm(a, axis=1) for a in (e, x)]
    weight = np.where(error == 0, 1., error*norm)
    offset = e.sum(1)**2/x.shape[1]/weight
    contrast = np.einsum('ij,ij->i', axis, e)**2/weight
    return {'': error/norm, '_offset': offset, '_contrast': contrast, '_residual': error/norm-offset-contrast}


def audit(state, model, mode, cal, tests, ids, folder):
    x, y, scale = design(model, cal, mode)
    w = np.linalg.lstsq(np.vstack([x, .1*np.eye(16, 17)]), np.vstack([y*scale, np.zeros((16, 2))]), rcond=None)[0]
    for i, key in enumerate(('field', 'magnitude')):
        close(w[:-1, i], state[key].numpy())
        close(w[-1, i], state[key+'_bias'].item())
    expected, means = {}, {}
    with np.load(folder/'fields.npz') as saved:
        np.testing.assert_array_equal(ids, saved['ids'])
        for domain, frames in tests.items():
            x, _, scale = design(model, frames, mode)
            density = frames[2]
            field, magnitude = (x@w/scale).T.reshape(2, *density.shape)
            for label, pred in [('field', field), ('derived', gradient(field)), ('magnitude', magnitude)]:
                key = domain+'_'+label
                close(pred, saved[key])
                for suffix, values in scores(pred, density if label == 'field' else gradient(density)).items():
                    means[key+suffix] = float(values.mean())
                    for case, pair in zip(ids, values.reshape(-1, 2), strict=True):
                        for branch, value in zip(('continue', 'turn'), pair, strict=True):
                            expected[key+suffix, f'scene-{case}', branch] = value
    values = read(folder/'results.json')['values']
    actual = {(r['metric'], r['case'], r['group']['future']): r['value'] for r in values}
    require(len(actual) == len(values) and actual.keys() == expected.keys(), 'Missing, repeated or extra observations.')
    close(list(actual.values()), [expected[key] for key in actual])
    return means


def estimate(values):
    avg = mean(values)
    radius = 2.200985160082949*stdev(values)/len(values)**.5
    return dict(mean=avg, low=avg-radius, high=avg+radius)


@torch.no_grad()
def verify(directory, quick, replay=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    repeat = products(replay) if replay else {}
    seeds = SHORT if quick else FULL
    require(len(runs) == 1+10*len(seeds) and (not replay or runs.keys() == repeat.keys()), 'Wrong project size.')
    data = runs['datasets/plumes', '']
    start = 44_000_000 if quick else 41_000_000
    train, valid, ids = [range(start+i*10**6, start+i*10**6+n)
                         for i, n in enumerate((4, 2, 4) if quick else (96, 32, 64))]
    with np.load(data/'train.npz') as raw:
        np.testing.assert_array_equal(raw['ids'], train)
        for key, array in zip(('frames', 'actions'), simulate(train), strict=True):
            np.testing.assert_array_equal(raw[key], array)
    hashes = [h for rows in read(data/'scenes.json').values() for h in rows.values()]
    require(len(set(hashes)) == len(hashes) == len(train)+len(valid)+2*len(ids), 'Repeated or missing scenes.')
    cal = panel(data, 'validation', valid, 'ordinary')
    tests = {domain: panel(data, 'test', ids, domain) for domain in ('ordinary', 'sharp')}
    rows = {}
    for seed in seeds:
        initial = set()
        for arm in ('direct', 'jepa'):
            name = f'{arm}-s{seed}'
            recipe = ('recipes/'+name, '')
            fit = read(runs[recipe]/'fit.json')
            steps = 8 if quick else (698 if arm == 'direct' else 687)
            require(fit['config']['seed'] == seed and fit['config']['objective'] == arm and fit['steps'] == steps
                    and fit['flops_per_step'] == (202604544 if arm == 'direct' else 205848576), 'Training drift.')
            windows = torch.randint(2*len(train)*41, (steps, 8), generator=torch.Generator().manual_seed(seed+1))
            require(hashlib.sha256(windows.numpy().astype('<i8').tobytes()).hexdigest() == fit['windows_sha256'],
                    'Window stream mismatch.')
            initial.add((fit['initial_sha256'], fit['prefix_sha256']))
            model = JEPA(16).eval()
            for i, mode in enumerate(MODES):
                filename = mode+'.safetensors'
                state = load_file(runs[recipe]/filename)
                require(state['mode'].item() == i, 'Mode mismatch.')
                np.testing.assert_array_equal(state['calibration'].numpy(), valid)
                if i == 0:
                    model.load_state_dict({k: state[k] for k in model.state_dict()})
                require(all(torch.equal(state[k], v) for k, v in model.state_dict().items()), 'Backbone changed.')
                subject = mode+'-'+name
                key = ('benchmarks/test', subject)
                if replay:
                    copy = load_file(repeat[recipe]/filename)
                    require(state.keys() == copy.keys() and all(state[k].dtype == copy[k].dtype and
                            torch.equal(v, copy[k]) for k, v in state.items()), 'Replay weights changed.')
                    require(read(runs[key]/'results.json')['values'] == read(repeat[key]/'results.json')['values'],
                            'Replay scores changed.')
                rows[subject] = audit(state, model, mode, cal, tests, ids, runs[key])
        require(len(initial) == 1, 'Training initialization or paired windows changed.')
    report = dict(quick=quick, replay=bool(replay), rows=rows)
    if not quick:
        def change(arm, seed):
            return rows[f'both-{arm}-s{seed}']['sharp_field'] - rows[f'raw-{arm}-s{seed}']['sharp_field']
        report['primary'] = estimate([change('jepa', s) for s in seeds])
        report['interaction'] = estimate([change('jepa', s)-change('direct', s) for s in seeds])
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--replay', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.outputs, args.quick, args.replay), indent=2, allow_nan=False))
