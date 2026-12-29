"""Verify both training panels, archived controls and paired readout interactions for W28."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from verify import products, read, require
from verify_readouts import SEEDS, check_model, panel
from simulate import simulate

WIDTHS = ('ordinary', 'narrow')
PANELS = ('ordinary', 'sharp')


def training(data, quick):
    ids = range(9_000_000, 9_000_004) if quick else range(6_000_000, 6_000_096)
    with np.load(data/'train.npz') as saved:
        np.testing.assert_array_equal(saved['ids'], ids)
        for key, width in [('frames', 1.), ('narrow', .5)]:
            frames, commands = simulate(ids, width)
            np.testing.assert_array_equal(frames, saved[key])
            np.testing.assert_array_equal(commands, saved['actions'])
    scenes = read(data/'scenes.json')
    hashes = [digest for group in scenes.values() for digest in group.values()]
    require(len(hashes) == len(set(hashes)) == (18 if quick else 352), 'Repeated or missing initial states.')


def same_weights(recipe, reference):
    a, b = (load_file(folder/'probe.safetensors') for folder in (recipe, reference))
    require(a.keys() == b.keys() and all(a[k].dtype == b[k].dtype and torch.equal(a[k], b[k]) for k in a),
            f'Weights differ for {recipe.name}.')


def verify_fit(recipe, seed, width, arm, quick):
    fit = read(recipe/'fit.json')
    cfg = fit['config']
    steps = 8 if quick else {'direct': 698, 'jepa': 687}[arm]
    require((cfg['seed'], cfg['training_width'], cfg['objective'], cfg['width'], cfg['batch'], cfg['conditioned']) ==
            (seed, width, arm, 16, 8, True), 'Unexpected training configuration.')
    cost = dict(direct=202604544, jepa=205848576)[arm]
    require(fit['steps'] == steps and fit['flops_per_step'] == cost, 'Wrong training work.')
    generator = torch.Generator().manual_seed(seed+1)
    draws = torch.randint((4 if quick else 96)*2*41, (steps, 8), generator=generator).numpy().astype('<i8')
    require(hashlib.sha256(draws.tobytes()).hexdigest() == fit['windows_sha256'], 'Window sequence differs.')
    require(hashlib.sha256(draws[:687].tobytes()).hexdigest() == fit['prefix_sha256'], 'Window prefix differs.')
    return fit['initial_sha256']


def contrast(rows, domain):
    def gap(row, width):
        return row[width]['jepa'][domain]['change'] - row[width]['direct'][domain]['change']

    by_seed = [gap(row, 'narrow') - gap(row, 'ordinary') for row in rows]
    effect = mean(by_seed)
    margin = stdev(by_seed) * 2.200985160082949 / len(by_seed)**.5  # t(11), two-sided 95%
    return dict(ordinary=mean(gap(row, 'ordinary') for row in rows),
                narrow=mean(gap(row, 'narrow') for row in rows), differences=by_seed,
                interaction=effect, low=effect-margin, high=effect+margin)


@torch.no_grad()
def verify(folder, quick, original=None, replay=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(folder)
    controls = products(original) if original else None
    repeat = products(replay) if replay else None
    if repeat is not None:
        require(repeat.keys() == runs.keys(), 'Replay product set differs.')
    seeds = (307, 311) if quick else SEEDS
    require(len(runs) == 1+8*len(seeds), 'Expected a complete training-width study.')
    data = runs['datasets/plumes', '']
    training(data, quick)
    calibration_ids = range(10000000, 10000002) if quick else range(7000000, 7000032)
    tests = range(11000000, 11000004) if quick else range(8000000, 8000064)
    calibration = panel(data, 'validation', calibration_ids, 'ordinary')
    cases = {k: panel(data, 'test', tests, k) for k in PANELS}
    rows = []
    for seed in seeds:
        row, initial = dict(seed=seed), set()
        for width in WIDTHS:
            row[width] = {}
            for arm in ('direct', 'jepa'):
                name = f'{width}-{arm}-s{seed}'
                key, score = ('recipes/'+name, ''), ('benchmarks/test', name)
                recipe = runs[key]
                initial.add(verify_fit(recipe, seed, width, arm, quick))
                if controls is not None and width == 'ordinary':
                    same_weights(recipe, controls[f'recipes/{arm}-s{seed}', ''])
                if repeat is not None:
                    same_weights(recipe, repeat[key])
                    require(read(runs[score]/'results.json')['values'] == read(repeat[score]/'results.json')['values'],
                            'Replay measurements differ.')
                row[width][arm] = check_model(recipe, runs[score], calibration, cases, calibration_ids, tests)
        require(len(initial) == 1, 'Backbone initialization differs within seed.')
        rows.append(row)
    result = dict(quick=quick, seeds=rows, checked_controls=controls is not None, checked_replay=repeat is not None)
    if not quick:
        result.update({domain: contrast(rows, domain) for domain in PANELS})
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('products', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--original', type=Path, help='verified readout replication export')
    parser.add_argument('--replay', type=Path, help='second training-width export')
    args = parser.parse_args()
    print(json.dumps(verify(args.products, args.quick, args.original, args.replay), indent=2, allow_nan=False))
