"""Reconstruct the physical controls with NumPy ridge and a scalar threshold search."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from prepare_constraints import FULL, SHORT
from verify import products, read, require
from verify_readouts import JEPA, close, gradient, panel, simulate


def roots(field, totals):
    """Find the shift giving the requested sum after clipping, independently of the active-set solver."""
    low = field.min((1, 2), keepdims=True)-totals
    high = field.max((1, 2), keepdims=True)
    for _ in range(60):
        midpoint = (low+high)/2
        y = np.maximum(field-midpoint, 0.)
        excess = y.sum((1, 2), keepdims=True) > totals
        low, high = np.where(excess, midpoint, low), np.where(excess, high, midpoint)
    result = np.maximum(field-high, 0.)
    close(result.sum((1, 2), keepdims=True), totals)
    return result


def design(model, case, scaled):
    x, u, y = case
    field = x.numpy().astype('f8')
    factor = 64/field.sum((1, 2), keepdims=True) if scaled else 1.
    features = model(torch.from_numpy((field*factor).astype('f4')), u, True)
    matrix = features.movedim(1, -1).numpy().reshape(-1, 16).astype('f8')
    return np.column_stack([matrix, np.ones(len(matrix))]), factor


def forecasts(state, calibration, cases):
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    predictions = {d: {} for d in cases}
    for scaled in (False, True):
        x, factor = design(model, calibration, scaled)
        target = calibration[2]
        matrix = np.vstack([x, .1*np.eye(16, 17)])
        weights = {}
        for key, truth in ([('scaled', target*factor)] if scaled else
                           [('density', target), ('magnitude', gradient(target))]):
            w = np.linalg.lstsq(matrix, np.r_[truth.ravel(), np.zeros(16)], rcond=None)[0]
            close(w[:-1], state[key].numpy())
            close(w[-1], state[key+'_bias'].item())
            weights[key] = w
        for domain, case in cases.items():
            x, factor = design(model, case, scaled)
            fields = predictions[domain]
            shape = case[2].shape
            if scaled:
                fields['scaled'] = (x@weights['scaled']).reshape(shape)/factor
            else:
                fields['learned'] = (x@weights['magnitude']).reshape(shape)
                raw = fields['raw'] = (x@weights['density']).reshape(shape)
                total = case[0].numpy().sum((1, 2), dtype='f8', keepdims=True)
                fields['joint'] = roots(raw, total)
                fields['mass'] = raw-raw.mean((1, 2), keepdims=True)+total/raw[0].size
                fields['positive'] = np.maximum(raw, 0.)
                close(gradient(raw), gradient(fields['mass']))
    predictions['sink'] = predictions['sharp']
    return predictions


def audit(folder, name, fields, truths, ids, physics):
    mode = name.split('-')[0]
    expected, summary = {}, {}
    with np.load(folder/'fields.npz') as saved:
        np.testing.assert_array_equal(ids, saved['ids'])
        np.testing.assert_array_equal(saved['sink'], saved['sharp'])
        for domain, y in truths.items():
            field = fields[domain][mode]
            close(field, saved[domain])
            front = gradient(y)
            scores = {}
            for metric, prediction, target in [('density', field, y), ('front', gradient(field), front),
                                               ('learned', fields[domain]['learned'], front)]:
                scores[metric] = np.sqrt(((prediction-target)**2).sum((1, 2))/(target**2).sum((1, 2)))
            if physics:
                # Use the verified stored field for signs at the zero boundary.
                total = y.sum((1, 2))
                scores['mass_error'] = np.abs(saved[domain].sum((1, 2))-total)/total
                scores['negative_fraction'] = np.mean(saved[domain] < 0, axis=(1, 2))
            for metric, values in scores.items():
                key = domain+'_'+metric
                summary[key] = float(values.mean())
                for case, pair in zip(ids, values.reshape(-1, 2), strict=True):
                    for branch, value in zip(('continue', 'turn'), pair, strict=True):
                        expected[key, f'scene-{case}', branch] = value
    result = read(folder/'results.json')
    values = result['values']
    actual = {(r['metric'], r['case'], r['group']['future']): r['value'] for r in values}
    require(result['subject'] == name and len(values) == len(actual) and actual.keys() == expected.keys(),
            'Missing, repeated or incorrect results.')
    close(list(actual.values()), [expected[k] for k in actual])
    return summary


def compare(rows, domain, arm, baseline, candidate):
    def effect(target):
        metric = domain+'_'+target
        diff = [rows[f'{candidate}-{arm}-s{s}'][metric]-rows[f'{baseline}-{arm}-s{s}'][metric] for s in FULL]
        delta = 2.200985160082949*stdev(diff)/len(diff)**.5
        return dict(mean=mean(diff), low=mean(diff)-delta, high=mean(diff)+delta, changes=diff)
    field, front = effect('density'), effect('front')
    return dict(density=field, front=front, met=field['high'] < -.01 and front['high'] < .005)


@torch.no_grad()
def verify(directory, quick, replay=None, physics=False):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    repeat = products(replay) if replay else {}
    seeds = SHORT if quick else FULL
    require(len(runs) == 1+12*len(seeds) and (not replay or repeat.keys() == runs.keys()), 'Wrong project size.')
    data = runs['datasets/plumes', '']
    start = 54_000_000 if quick else 51_000_000
    train, valid, ids = [range(start+i*10**6, start+i*10**6+n)
                         for i, n in enumerate((4, 2, 4) if quick else (96, 32, 64))]
    with np.load(data/'train.npz') as raw:
        np.testing.assert_array_equal(raw['ids'], train)
        for key, array in zip(('frames', 'actions'), simulate(train), strict=True):
            np.testing.assert_array_equal(raw[key], array)
    hashes = [h for table in read(data/'scenes.json').values() for h in table.values()]
    require(len(hashes) == len(set(hashes)) == len(train)+len(valid)+2*len(ids), 'Repeated or missing scenes.')
    cal = panel(data, 'validation', valid, 'ordinary')
    cases = {d: panel(data, 'test', ids, d) for d in ('ordinary', 'sharp')}
    truths = {d: p[2] for d, p in cases.items()}
    truths['sink'] = (truths['sharp']*.75).astype('f4').astype('f8')
    with np.load(data/'test.npz') as saved:
        np.testing.assert_array_equal(saved['sink'][:, :, 0], saved['sharp'][:, :, 0])
        np.testing.assert_array_equal(saved['sink'][:, :, 1].reshape(-1, 24, 24), truths['sink'])
    rows = {}
    for seed in seeds:
        initial = set()
        for arm in ('direct', 'jepa'):
            name = f'{arm}-s{seed}'
            prefix = ('recipes/'+name, '')
            fit = read(runs[prefix]/'fit.json')
            steps = 8 if quick else (698 if arm == 'direct' else 687)
            require(fit['config']['objective'] == arm and fit['config']['seed'] == seed and fit['steps'] == steps
                    and fit['flops_per_step'] == (202604544 if arm == 'direct' else 205848576), 'Schedule drift.')
            draw = torch.randint(2*len(train)*41, (steps, 8), generator=torch.Generator().manual_seed(seed+1))
            require(hashlib.sha256(draw.numpy().astype('<i8').tobytes()).hexdigest() == fit['windows_sha256'],
                    'Window sequence changed.')
            initial.add((fit['initial_sha256'], fit['prefix_sha256']))
            state = load_file(runs[prefix]/'probes.safetensors')
            np.testing.assert_array_equal(state['calibration'].numpy(), valid)
            if replay:
                copy = load_file(repeat[prefix]/'probes.safetensors')
                require(state.keys() == copy.keys() and all(v.dtype == copy[k].dtype and torch.equal(v, copy[k])
                        for k, v in state.items()), 'Replay tensors changed.')
            predictions = forecasts(state, cal, cases)
            for mode in ('raw', 'positive', 'mass', 'joint', 'scaled'):
                subject = mode+'-'+name
                key = ('benchmarks/test', subject)
                rows[subject] = audit(runs[key], subject, predictions, truths, ids, physics)
                if replay:
                    require(read(runs[key]/'results.json')['values'] == read(repeat[key]/'results.json')['values'],
                            'Replay scores changed.')
        require(len(initial) == 1, 'Mismatched initializations or draws.')
    report = dict(quick=quick, replay=bool(replay), rows=rows)
    if not quick:
        report['primary'] = compare(rows, 'sharp', 'jepa', 'raw', 'joint')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--physics', action='store_true', help='Require the six additional physical diagnostics.')
    args = parser.parse_args()
    print(json.dumps(verify(args.outputs, args.quick, args.replay, args.physics), indent=2, allow_nan=False))
