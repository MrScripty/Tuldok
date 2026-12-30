"""Check W57 exports using original W17 and W19 weights and separate transport and scoring code."""
import argparse
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS, JEPA, products, require
from simulate import setup, simulate
from verify_pattern import magnitude, table


def check(actual, expected):
    require(np.shape(actual) == np.shape(expected), 'Unexpected shape.')
    np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-8, equal_nan=False)


def advance(x, velocities):
    # Gather incoming material from each neighbour, separately from outgoing material.
    diffusivity = .015+.03*x/(1+x)
    moved = np.zeros_like(x)
    for axis, velocity in zip((-1, -2), velocities.transpose(3, 0, 1, 2), strict=True):
        positive = (velocity.clip(min=0)+diffusivity)*x
        negative = ((-velocity).clip(min=0)+diffusivity)*x
        moved += np.roll(positive, 1, axis) + np.roll(negative, -1, axis) - positive - negative
    return x+moved


def controls(ids, scale):
    frames, actions = simulate(ids, scale)
    initial, original = map(np.stack, zip(*(setup(int(i), scale) for i in ids), strict=True))
    neutral = initial
    for t in range(16):
        neutral = advance(neutral, original[:, :, t].sum(axis=1)*.5)
    truth = np.concatenate([frames[:, :, 16], neutral[:, None].astype('f4')], 1).astype('f8')
    commands = np.concatenate([actions[:, :, 8:16], original[:, :, 8:16].mean(1, keepdims=True).astype('f4')], 1)
    return (torch.from_numpy(np.repeat(frames[:, 0, 8], 3, axis=0)),
            torch.from_numpy(commands.reshape(-1, 8, 24, 24, 2)), truth)


def errors(pair, truth, route, midpoint):
    base = (pair[:, :, 0]+pair[:, :, 1])/2 if midpoint else pair[:, :, 2]
    shift = (base[1]-base[0])[:, None]
    fields = [pair[0, :, :2], pair[1, :, :2]-shift, pair[0, :, :2]+shift, pair[1, :, :2]]
    if route != 'density':
        truth = magnitude(truth)

    def loss(field, target):
        if route == 'via_density':
            field = magnitude(field)
        return np.sqrt(np.sum((field-target)**2, axis=(-1, -2))/np.sum(target**2, axis=(-1, -2)))

    return np.stack([loss(f, truth[:, :2]) for f in fields]), loss(pair[:, :, 2], truth[:, 2])


def verify_means(row, values, control, learned):
    dd, dj, jd, jj = values
    background, response = (jd, dj) if learned else (dj, jd)
    high, low = (dd, jj) if learned else (jj, dd)
    expected = [dd, jj, *control, (control[0]-control[1])*(1 if learned else -1), high-low,
                high-response, background-low, high-background, response-low, (high-low)-(high-response)-(high-background)]
    keys = 'direct jepa neutral_direct neutral_jepa neutral_gap gap response_first response_last ' \
           'background_first background_last interaction'
    check([float(row[key]) for key in keys.split()], expected)


def decision(rows, learned, part):
    dd, dj, jd, jj = rows.mean(axis=0)
    high, low = (dd, jj) if learned else (jj, dd)
    middle = (high+low)/2
    first, other = (dj, jd) if learned else (jd, dj)
    if part == 'background':
        first, other = other, first
    return int(high > low and first < middle < other)


@torch.no_grad()
def verify(directory, six, twelve):
    torch.set_num_threads(1)
    output = products(directory)
    report = output['steps/exchange', '']
    labels = ('cohort', 'width', 'route', 'split')
    summary = table(report/'summary.csv', labels)
    fits = table(report/'fits.csv', (*labels, 'seed'))
    require(len(summary) == 24 and len(fits) == 216, 'Incomplete table.')
    ids = np.arange(93_000_000, 93_000_064)
    count = 0
    with (np.load(output['steps/predict', '']/'forecasts.npz') as saved,
          np.load(report/'errors.npz') as panel):
        for archive in (saved, panel):
            np.testing.assert_array_equal(archive['ids'], ids)
        for cohort, origin in [('six', six), ('twelve', twelve)]:
            seeds = COHORTS[cohort]
            for archive in (saved, panel):
                np.testing.assert_array_equal(archive[cohort], seeds)
            sources = products(origin)
            for width, scale in [('ordinary', 1.), ('sharp', .5)]:
                x, u, truth = controls(ids, scale)
                check(saved[width], truth)
                pairs = []
                for seed in seeds:
                    fields = {'density': [], 'magnitude': []}
                    for arm in ('direct', 'jepa'):
                        state = load_file(sources[f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                        model = JEPA(16).eval()
                        model.load_state_dict({k: state[k] for k in model.state_dict()})
                        features = model(x, u, True).numpy().astype('f8')
                        for name in fields:
                            pred = np.einsum('nchw,c->nhw', features, state[name].numpy())+state[name+'_bias'].item()
                            pred = pred.reshape(truth.shape)
                            check(saved[f'{width}/{cohort}/{seed}/{arm}/{name}'], pred)
                            fields[name].append(pred)
                    pairs.append(fields)
                for route in ('density', 'learned', 'via_density'):
                    prefix = f'{cohort}/{width}/{route}/'
                    learned = route == 'learned'
                    for split in ('neutral', 'midpoint'):
                        key = cohort, width, route, split
                        results = [errors(np.stack(pair['magnitude' if learned else 'density']), truth, route,
                                          split == 'midpoint') for pair in pairs]
                        values, neutral = map(np.stack, zip(*results, strict=True))
                        check(panel[prefix+split], values)
                        check(panel[prefix+'control'], neutral)
                        count += values.size + (neutral.size if split == 'neutral' else 0)
                        means, controls_ = values.mean((2, 3)), neutral.mean(2)
                        for seed, scores, control in zip(seeds, means, controls_, strict=True):
                            verify_means(fits[(*key, str(seed))], scores, control, learned)
                        row = summary[key]
                        verify_means(row, means.mean(0), controls_.mean(0), learned)
                        for part in ('response', 'background'):
                            require(int(row[part+'_passes']) == decision(means, learned, part), 'Decision mismatch.')
                            passed = sum(decision(np.delete(means, i, axis=0), learned, part) for i in range(len(seeds)))
                            require(int(row[part+'_omissions_passing']) == passed, 'Omission mismatch.')
    print('Verified', count, 'errors,', len(fits), 'fit rows and', len(summary), 'summaries.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('directory', 'six', 'twelve'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    verify(args.directory, args.six, args.twelve)
