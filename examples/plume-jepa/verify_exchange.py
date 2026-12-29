"""Rebuild switched forecasts with functional layers and check every exported case offline."""
import argparse
from collections import defaultdict
import csv
from itertools import product
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch
from torch.nn import functional as F

from verify import products, require
from prepare_commands import FULL
from simulate import simulate

ARMS = ('scaled', 'paired')
READOUTS = (*ARMS, 'refit')
METRICS = ('shared', 'response', 'total', 'density')


def panel(ids, width):
    frames, commands = simulate(ids, width)
    x = torch.from_numpy(frames[:, :, 8:9]).flatten(0, 1)
    u = torch.from_numpy(commands[:, :, 8:16]).flatten(0, 1)
    y = frames[:, :, 16].astype('f8')
    return x, u, y


def features(data, encoder, predictor):
    def layer(state, prefix, x, pad=True):
        if pad:
            x = F.pad(x, [1]*4, mode='circular')
        return F.conv2d(x, state[prefix+'.weight'], state[prefix+'.bias'])

    x, u, _ = data
    h = F.gelu(layer(encoder, 'context.0', x))
    h = layer(encoder, 'context.2', h, False)
    h = F.layer_norm(h.permute(0, 2, 3, 1), [16]).permute(0, 3, 1, 2)
    channels = torch.cat([u[:, t].permute(0, 3, 1, 2)*4 for t in range(8)], dim=1)
    z = F.gelu(layer(predictor, 'predictor.0', torch.cat([h, channels], dim=1)))
    combined = h + layer(predictor, 'predictor.2', z)
    design = F.layer_norm(combined.permute(0, 2, 3, 1), [16]).numpy().reshape(-1, 16)
    return np.column_stack((design.astype('f8'), np.ones(len(design))))


def scores(prediction, truth):
    square = lambda a: (a*a).sum(axis=(-2, -1))
    residual = prediction - truth
    energy = square(truth).sum(axis=1)
    total = square(residual).sum(axis=1)/energy
    response = square(residual[:, 1] - residual[:, 0])/(2*energy)
    density = np.sqrt(square(residual)/square(truth)).mean(axis=1)
    return np.column_stack((total-response, response, total, density))


def read(path):
    groups = defaultdict(dict)
    with path.open(newline='') as source:
        for row in csv.DictReader(source):
            group = int(row['seed']), row['domain'], row['encoder'], row['predictor'], row['readout']
            family = int(row['family'])
            require(family not in groups[group], 'Repeated family.')
            groups[group][family] = [float(row[k]) for k in METRICS]
    return groups


def check(root, outputs, quick):
    ids = range(70_000_000, 70_000_004) if quick else range(69_000_000, 69_000_064)
    calibration = panel(range(62_000_000, 62_000_032), 1.)
    tests = dict(ordinary=panel(ids, 1.), sharp=panel(ids, .5))
    groups = read(products(outputs)['steps/exchange', '']/'cases.csv')
    for seed in FULL[:2] if quick else FULL:
        states = {name: load_file(root/str(seed)/f'{name}-687.safetensors') for name in ARMS}
        heads = {name: np.r_[s['density'].numpy(), s['density_bias'].item()] for name, s in states.items()}
        for left, right in product(states, repeat=2):
            pair = states[left], states[right]
            design = features(calibration, *pair)
            heads['refit'] = np.linalg.lstsq(np.vstack([design, .1*np.eye(16, 17)]),
                                            np.r_[calibration[2].ravel(), np.zeros(16)], rcond=None)[0]
            for domain, test in tests.items():
                design = features(test, *pair)
                truth = test[2]
                for name, head in heads.items():
                    key = (seed, domain, left, right, name)
                    rows = groups.pop(key)
                    require(sorted(rows) == list(ids), 'Unexpected families.')
                    data = np.array([rows[i] for i in ids])
                    calculated = scores((design @ head).reshape(truth.shape), truth)
                    np.testing.assert_allclose(data, calculated, rtol=1e-8, atol=1e-9, equal_nan=False, err_msg=str(key))
                    yield dict(seed=seed, domain=domain, encoder=left, predictor=right, readout=name,
                               **dict(zip(METRICS, data.mean(axis=0), strict=True)))
    require(not groups, 'Extra comparison groups.')


def primary(rows):
    scaled, paired = ARMS
    for metric in METRICS:
        values = {(r['seed'], r['predictor']): r[metric] for r in rows
                  if r['domain'] == 'sharp' and r['encoder'] == r['readout'] == scaled}
        delta = [values[s, paired] - values[s, scaled] for s in FULL]
        half = 2.20098516009164 * stdev(delta) / len(delta)**.5
        print(metric, mean(delta), mean(delta)-half, mean(delta)+half, 'decreases', sum(d < 0 for d in delta))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('means', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    rows = list(check(args.source, args.outputs, args.quick))
    with args.means.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    if not args.quick:
        primary(rows)
