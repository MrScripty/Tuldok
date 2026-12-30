"""Replay the teacher comparison from verified product exports, with optional historical controls."""
import argparse
import json
from pathlib import Path
from statistics import mean

import numpy as np
from safetensors.torch import load_file
import torch

from verify import products, read, require
from verify_components import check_subject

SEEDS = dict(quick=(307, 311), six=(71, 83, 97, 109, 127, 139),
             twelve=(203, 211, 223, 227, 233, 239, 251, 263, 269, 277, 281, 293))
ARMS = ('direct', 'jepa', 'radial', 'center')


def decision(rows, metric, arm):
    """Measure gap closure in the direction fixed for this readout."""
    sign = 1 if metric.endswith(('_components', '_raw')) else -1
    gaps = [sign*(r['direct'][metric]-r['jepa'][metric]) for r in rows]
    shifts = [sign*(r[arm][metric]-r['jepa'][metric]) for r in rows]
    margins = [s-g/2 for s, g in zip(shifts, gaps, strict=True)]
    misses = []
    for i, row in enumerate(rows):
        if mean(gaps[:i]+gaps[i+1:]) <= 0 or mean(margins[:i]+margins[i+1:]) <= 0:
            misses.append(row['seed'])
    return dict(gap=mean(gaps), closure=mean(shifts), minimum=min(shifts), maximum=max(shifts),
                opposite_or_tied=[r['seed'] for r, s in zip(rows, shifts, strict=True) if s <= 0],
                failed_omissions=misses, passed=mean(gaps) > 0 and mean(margins) > 0 and not misses)


def check_data(folder, cohort, parent):
    quick = cohort == 'quick'
    starts = {'six': (4, 5), 'twelve': (7, 8), 'quick': (10, 11)}
    cal, test = starts[cohort]
    train = {'quick': np.arange(9_000_000, 9_000_004), 'six': np.random.default_rng(741).permutation(120)[:96],
             'twelve': np.arange(6_000_000, 6_000_096)}[cohort]
    for split, ids in [('train', train), ('validation', cal*10**6 + np.arange(2 if quick else 32)),
                       ('test', test*10**6 + np.arange(4 if quick else 64))]:
        with np.load(folder/(split+'.npz')) as actual:
            np.testing.assert_array_equal(actual['ids'], ids)
            if parent:
                panel = cohort == 'six' and split != 'train'
                source = parent['datasets/panel' if panel else 'datasets/plumes', '']
                name = 'train' if panel and split == 'validation' else split
                same_arrays(actual, source/(name+'.npz'))


def same_arrays(observed, other):
    with np.load(other) as expected:
        require(set(observed.files) == set(expected.files), 'Different saved fields.')
        for key in expected.files:
            np.testing.assert_array_equal(observed[key], expected[key], strict=True)


def check_fit(recipe, reference, historical):
    actual, old = [load_file(p/'probe.safetensors') for p in (recipe, reference)]
    if not historical:
        require(actual.keys() == old.keys(), 'Changed tensor inventory.')
    required = {key for key in old if key.startswith(('context.', 'predictor.', 'target.'))}
    require(required and required <= actual.keys(), 'Missing backbone tensors.')
    for key, tensor in actual.items():
        # The six-pair parent did not export the direct training head.
        if historical and key.startswith('head.') and key not in old:
            continue
        torch.testing.assert_close(tensor, old[key], atol=0, rtol=0)
    fit, previous = [read(p/'fit.json') for p in (recipe, reference)]
    for key in ('steps', 'windows_sha256', 'initial_sha256', 'prefix_sha256', 'last_loss', 'flops_per_step'):
        require(fit[key] == previous[key], 'Changed fit record for '+key)


@torch.no_grad()
def verify(directory, cohort, replay=None, historical=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    repeat = products(replay) if replay else None
    parent = products(historical) if historical else None
    seeds = SEEDS[cohort]
    require(len(runs) == 1 + 8*len(seeds), 'Unexpected product count.')
    data = runs['datasets/plumes', '']
    check_data(data, cohort, parent)
    if repeat is not None:
        require(runs.keys() == repeat.keys(), 'Unexpected replay products.')
        for key in ('train.npz', 'validation.npz', 'test.npz'):
            with np.load(data/key) as observed:
                same_arrays(observed, repeat['datasets/plumes', '']/key)
    rows = []
    with np.load(data/'validation.npz') as calibration, np.load(data/'test.npz') as panel:
        for seed in seeds:
            row, pairing = dict(seed=seed), set()
            for arm in ARMS:
                name = f'{arm}-s{seed}'
                recipe, output = ('recipes/'+name, ''), ('benchmarks/test', name)
                fit = read(runs[recipe]/'fit.json')
                cfg = fit['config']
                steps = 8 if cohort == 'quick' else 687
                require(cfg['seed'] == seed and cfg['objective'] == arm and cfg['paired_steps'] == steps
                        and fit['steps'] == (698 if arm == 'direct' and steps == 687 else steps),
                        'Unexpected training configuration.')
                if arm != 'direct':
                    require(fit['windows_sha256'] == fit['prefix_sha256'], 'Unexpected extra windows.')
                pairing.add((fit['initial_sha256'], fit['prefix_sha256']))
                if parent is not None and arm in ('direct', 'jepa'):
                    check_fit(runs[recipe], parent[recipe], cohort == 'six')
                row[arm] = check_subject(runs[recipe], runs[output], name, calibration, panel, score_field=True)
                if repeat is not None:
                    check_fit(runs[recipe], repeat[recipe], False)
                    with np.load(runs[output]/'fields.npz') as fields:
                        same_arrays(fields, repeat[output]/'fields.npz')
                    require(read(runs[output]/'results.json')['values'] == read(repeat[output]/'results.json')['values'],
                            'Replay scores differ.')
            require(len(pairing) == 1 and all(next(iter(pairing))), 'Unpaired fits.')
            rows.append(row)
    summary = {}
    for metric in rows[0]['direct']:
        means = {arm: mean(row[arm][metric] for row in rows) for arm in ARMS}
        summary[metric] = dict(means=means, radial=decision(rows, metric, 'radial'),
                               center=decision(rows, metric, 'center'))
    return dict(cohort=cohort, replayed=repeat is not None, historical=parent is not None, rows=rows, summary=summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('cohort', choices=SEEDS)
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--historical', type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), allow_nan=False, indent=2))
