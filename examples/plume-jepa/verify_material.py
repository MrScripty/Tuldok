"""W29. Audit paired material inputs, frozen forecasts and planned contrasts offline."""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from verify import products, read, require
from verify_readouts import SEEDS, check_model, panel
from simulate import setup, step

LEVELS = ('wide', 'narrow')
CELLS = tuple(product(LEVELS, repeat=2))
ARMS = ('direct', 'jepa')


def verify_training(folder, quick):
    ids = range(9000000, 9000004) if quick else range(6000000, 6000096)
    originals = {level: [setup(i, scale) for i in ids] for level, scale in zip(LEVELS, (1., .5), strict=True)}
    totals = {k: np.array([x.sum() for x, _ in v]) for k, v in originals.items()}
    for shape, amount in CELLS:
        with np.load(folder/'train'/f'{shape}-{amount}.npz') as data:
            np.testing.assert_array_equal(ids, data['ids'])
            commands = np.stack([u for _, u in originals['wide']])
            np.testing.assert_array_equal(commands.astype('f4'), data['actions'])
            frames = data['frames']
            actual = frames.sum((-2, -1), dtype='f8')
            np.testing.assert_allclose(actual/totals[amount][:, None, None], 1., atol=0, rtol=1e-6)
            # Reconstruct the two futures separately from the assigned mass and spatial profile.
            initial = np.stack([x for x, _ in originals[shape]])
            initial *= (totals[amount]/totals[shape])[:, None, None]
            for branch in range(2):
                state = initial
                np.testing.assert_array_equal(state.astype('f4'), frames[:, branch, 0])
                for t in range(48):
                    state = step(state, commands[:, branch, t])
                    np.testing.assert_array_equal(state.astype('f4'), frames[:, branch, t+1])
    scenes = read(folder/'scenes.json')
    hashes = [value for table in scenes.values() for value in table.values()]
    require(len(hashes) == len(set(hashes)) == (26 if quick else 544), 'Repeated or missing initial fields.')
    return float(np.mean(totals['narrow']/totals['wide']))


def same(runs, name, other, control):
    def weights(source, subject):
        return load_file(source['recipes/'+subject, '']/'probe.safetensors')

    a, b = weights(runs, name), weights(other, control)
    require(a.keys() == b.keys() and all(a[k].dtype == b[k].dtype and torch.equal(a[k], b[k]) for k in a),
            f'Weights changed for {name}.')

    def values(source, subject):
        return read(source['benchmarks/test', subject]/'results.json')['values']

    require(values(runs, name) == values(other, control), f'Scores changed for {name}.')


def effects(rows, domain):
    def gap(row, cell):
        scores = row[cell]
        return scores['jepa'][domain]['change'] - scores['direct'][domain]['change']

    def estimate(values):
        # Fixed full design with 12 paired seeds, two-sided t(11) interval.
        require(len(values) == 12, 'Use twelve complete training blocks for inference.')
        margin = 2.200985160082949*stdev(values)/len(values)**.5
        avg = mean(values)
        return dict(mean=avg, low=avg-margin, high=avg+margin, by_seed=values)

    wide, reduced, restored, narrow = [
        np.array([gap(row, g+'-'+a) for row in rows]) for g, a in CELLS]
    original = restored-wide
    low = narrow-reduced
    return dict(geometry_at_wide=estimate(original.tolist()), geometry_at_narrow=estimate(low.tolist()),
                amount_at_wide=estimate((reduced-wide).tolist()), amount_at_narrow=estimate((narrow-restored).tolist()),
                interaction=estimate((low-original).tolist()), combined=estimate((narrow-wide).tolist()))


@torch.no_grad()
def verify(folder, quick, previous=None, replay=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(folder)
    controls = products(previous) if previous else None
    repeat = products(replay) if replay else None
    seeds = (307, 311) if quick else SEEDS
    require(len(runs) == 1+16*len(seeds), 'Expected all eight fits and evaluations for every seed.')
    data = runs['datasets/plumes', '']
    ratio = verify_training(data, quick)
    validation = range(10000000, 10000002) if quick else range(7000000, 7000032)
    tests = range(11000000, 11000004) if quick else range(8000000, 8000064)
    calibration = panel(data, 'validation', validation, 'ordinary')
    cases = {k: panel(data, 'test', tests, k) for k in ('ordinary', 'sharp')}
    rows = []
    for seed in seeds:
        row, initial = dict(seed=seed), set()
        for shape, amount in CELLS:
            scores = row[shape+'-'+amount] = {}
            for arm in ARMS:
                name = f'{shape}-{amount}-{arm}-s{seed}'
                recipe = runs['recipes/'+name, '']
                fit = read(recipe/'fit.json')
                cfg = read(recipe/'actual.json')
                steps = 8 if quick else dict(direct=698, jepa=687)[arm]
                require(cfg == fit['config'] and
                        (cfg['geometry'], cfg['amount'], cfg['seed'], cfg['objective']) == (shape, amount, seed, arm),
                        'Training settings differ.')
                require(fit['steps'] == steps and fit['flops_per_step'] == dict(direct=202604544, jepa=205848576)[arm],
                        'Wrong training work.')
                gen = torch.Generator().manual_seed(seed+1)
                indices = torch.randint(2*(4 if quick else 96)*41, (steps, 8), generator=gen)
                require(hashlib.sha256(indices.numpy().astype('<i8').tobytes()).hexdigest() == fit['windows_sha256'],
                        'Unexpected window stream.')
                initial.add(fit['initial_sha256'])
                if controls is not None and shape == amount:
                    prefix = 'ordinary' if shape == 'wide' else 'narrow'
                    same(runs, name, controls, f'{prefix}-{arm}-s{seed}')
                if repeat is not None and shape != amount:
                    same(runs, name, repeat, name)
                scores[arm] = check_model(recipe, runs['benchmarks/test', name], calibration, cases, validation, tests)
        require(len(initial) == 1, 'Backbone initialization differs within seed.')
        rows.append(row)
    report = dict(quick=quick, mean_mass_ratio=ratio, rows=rows, controls=bool(previous), replay=bool(replay))
    if not quick:
        report.update({key: effects(rows, key) for key in cases})
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--previous', type=Path, help='matching training width study export')
    parser.add_argument('--replay', type=Path, help='export with at least the off-diagonal fits and evaluations')
    args = parser.parse_args()
    print(json.dumps(verify(args.outputs, args.quick, args.previous, args.replay), indent=2, allow_nan=False))
