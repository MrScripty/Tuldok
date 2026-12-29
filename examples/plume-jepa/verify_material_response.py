"""Independent scores and paired uncertainty for the frozen amount intervention."""
import argparse
import csv
import hashlib
from pathlib import Path
import statistics

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS
from tuldok_project.uncertainty import paired_t_margin
from verify import JEPA, products, read, require
from simulate import setup, simulate

SHAPES = ('sharp', 'ordinary')
AMOUNTS = ('low', 'high')
FIELDS = ('multiplier', 'peak', 'energy', 'raw', 'corrected', 'empty', 'prediction', 'truth')
PANELS = {'fresh': 83_000_000, 'prior': 82_000_000}


def check(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-8, equal_nan=False)


def advance(x, u):
    diffusion = x*(.015+.03*x/(1+x))
    y = x-4*diffusion
    for axis, speed in [(-1, u[..., 0]), (-2, u[..., 1])]:
        forward, reverse = x*speed.clip(min=0), x*(-speed).clip(min=0)
        y += np.roll(forward+diffusion, 1, axis)-forward
        y += np.roll(reverse+diffusion, -1, axis)-reverse
    return y


def scenes(start, seen):
    ids = range(start, start+128)
    inputs, truths = [], []
    for shape, width in enumerate((.5, 1.)):
        full, command = simulate(ids, width)
        x, u = map(np.stack, zip(*(setup(i, width) for i in ids), strict=True))
        for initial in full[:, 0, 0]:
            digest = hashlib.sha256(initial.tobytes()).hexdigest()
            require(digest not in seen, 'Duplicate initial field.')
            seen.add(digest)
        if shape:
            np.testing.assert_array_equal(command, previous)
        previous = command
        for t in range(8):
            x = advance(x, u[:, 0, t])
        np.testing.assert_array_equal(x.astype('f4'), full[:, 0, 8])
        inputs.append(x)
        truths.append(full[:, :, 16])
    mass = np.stack(inputs).sum((2, 3))
    require((mass[1] > mass[0]).all(), 'Unordered mass.')
    cases = {}
    for i, shape in enumerate(SHAPES):
        for j, amount in enumerate(AMOUNTS):
            factor = mass[j]/mass[i]
            observed = inputs[i]*factor[:, None, None]
            y = np.stack([observed, observed], axis=1)
            for t in range(8, 16):
                y = advance(y, u[:, :, t])
            check(y.sum((2, 3)), np.stack([mass[j], mass[j]], axis=1))
            if i == j:
                np.testing.assert_array_equal(y.astype('f4'), truths[i])
            cases[shape, amount] = (observed.astype('f4'), y.astype('f4').astype('f8'), factor)
    return torch.from_numpy(command[:, :, 8:16].reshape(-1, 8, 24, 24, 2)), cases


def scores(model, state, frame, actions):
    x = torch.from_numpy(np.repeat(frame, 2, axis=0))
    h = model(x, actions, True).numpy().astype('f8')
    y = np.einsum('bchw,c->bhw', h, state['density'].numpy()) + state['density_bias'].item()
    return y.reshape(len(frame), 2, -1)


def expected(real, zero, target, x, factor):
    target = target.reshape(len(x), 2, -1)
    centered = zero-zero.mean(1, keepdims=True)
    corrected = real-centered
    check(real.mean(1), corrected.mean(1))

    def response(y):
        return np.diff(y, axis=1)[:, 0]/2

    def square(y):
        return np.linalg.norm(y, axis=1)**2

    z = response(zero)
    return np.column_stack([factor, x.max((1, 2)), square(target.reshape(len(x), -1))/2,
                            square(response(real-target)), square(response(corrected-target)), square(z),
                            2*(response(real)*z).sum(1), 2*(response(target)*z).sum(1)])


def load(output):
    records = {}
    runs = products(output)
    with (runs['steps/amount', '']/'amount.csv').open() as f:
        for r in csv.DictReader(f):
            key = r['cohort'], int(r['seed']), r['arm'], r['panel'], r['shape'], r['amount'], int(r['family'])
            require(key not in records, 'Repeated score.')
            records[key] = [float(r[k]) for k in FIELDS]
    native = {}
    if ('steps/empty', '') in runs:
        with (runs['steps/empty', '']/'empty.csv').open() as f:
            for r in csv.DictReader(f):
                if r['panel'] == 'prior':
                    continue
                key = r['cohort'], int(r['seed']), r['arm'], r['panel'], int(r['family'])
                group = native.setdefault(key, {})
                require(r['region'] not in group, 'Repeated W45 region.')
                group[r['region']] = np.array([float(r[k]) for k in ('raw', 'matched', 'empty', 'interaction')])
    return records, native


@torch.no_grad()
def verify(six, twelve, output):
    data, native = load(output)
    compare = bool(native)
    training = {'six': products(six), 'twelve': products(twelve)}
    seen = set()
    for runs in training.values():
        for (name, _), folder in runs.items():
            if name.startswith('datasets/'):
                meta = read(folder/'scenes.json')
                for k in ('initial_sha256', 'ordinary', 'sharp'):
                    seen.update(meta.get(k, {}).values())
    require(seen, 'Missing initial field hashes.')
    result = {}
    for panel, start in PANELS.items():
        u, cases = scenes(start, seen)
        for cohort, seeds in COHORTS.items():
            for seed in seeds:
                for arm in ('direct', 'jepa'):
                    key = cohort, seed, arm
                    state = load_file(training[cohort][f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                    model = JEPA(16).eval()
                    model.load_state_dict({k: state[k] for k in model.state_dict()})
                    zero = scores(model, state, np.zeros((128, 24, 24), dtype='f4'), u)
                    values = []
                    for (shape, amount), (x, target, factor) in cases.items():
                        real = scores(model, state, x, u)
                        ids = range(start, start+128)
                        rows = np.array([data.pop((*key, panel, shape, amount, i)) for i in ids])
                        check(rows, expected(real, zero, target, x, factor))
                        check(rows[:, 3]-rows[:, 4], rows[:, 6]-rows[:, 7]-rows[:, 5])
                        if compare and panel == 'prior' and SHAPES.index(shape) == AMOUNTS.index(amount):
                            for i, row in zip(ids, rows, strict=True):
                                earlier = native.pop((*key, shape, i))
                                require(set(earlier) == {'front', 'core', 'background'}, 'Missing region.')
                                check([*row[3:6]/row[2], (row[6]-row[7])/row[2]], sum(earlier.values()))
                        values.append(rows)
                    result[(*key, panel)] = np.stack(values)
    require(not data and not native, 'Extra records.')
    return result
