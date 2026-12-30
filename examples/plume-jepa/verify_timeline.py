"""Check frozen states against the teacher-start grid and the command-access study."""
import argparse
from itertools import product
import json
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from verify import JEPA, error, products, read, require
from verify_access import close, design
from verify_components import gradient, solve
from verify_teacher import SEEDS, check_data, check_fit, same_arrays
from verify_teacher_start import training_trace
from command_access import SOURCES, TARGETS, VIEWS, WIDTHS
from jepa import initialize


def recalculate(states, steps, scores, calibration, test):
    """Solve a separate augmented least-squares system and check every future."""
    model = JEPA(16).eval()
    for step, measured in zip(steps, scores, strict=True):
        model.load_state_dict({key: states[f'{step}.{key}'] for key in model.state_dict()})
        sources, density = design(model, calibration, 'ordinary')
        weights = [solve(x, density) for x in sources]
        for w, width in enumerate(WIDTHS):
            panels, truth = design(model, test, width)
            for t, target in enumerate((truth, np.hypot(*gradient(truth)))):
                for k, x in enumerate(panels):
                    prediction = x @ weights[k][:-1, t] + weights[k][-1, t]
                    close(measured[w, t, k], error(prediction, target).reshape(len(test['ids']), 2))


def check_states(recipe, original, replay, steps, cfg):
    report = read(recipe/'fit.json')
    trace = training_trace(recipe, steps[-1])
    require(cfg.items() <= report['config'].items(), 'Changed seed, stream or objective.')
    for other in (original, replay):
        if other is not None:
            check_fit(recipe, other, False)
            require(report == read(other/'fit.json'), 'Changed training report.')
            require(trace == training_trace(other, steps[-1]), 'Changed loss or gradient trace.')
    initial = initialize(report['config']).state_dict()
    final = load_file(recipe/'probe.safetensors')
    states = load_file(recipe/'timeline.safetensors')
    require(states.keys() == {f'{step}.{k}' for k in initial for step in steps}, 'Wrong snapshot inventory.')
    for key in initial:
        for step, target in ((0, initial), (steps[-1], final)):
            torch.testing.assert_close(states[f'{step}.{key}'], target[key], rtol=0, atol=0)
    if replay:
        torch.testing.assert_close(load_file(replay/'timeline.safetensors'), states, rtol=0, atol=0)
    return states


def check_scores(folder, name, ids, steps, replay):
    with np.load(folder/'errors.npz') as doc:
        for key, values in dict(ids=ids, steps=steps, widths=WIDTHS, targets=TARGETS, sources=SOURCES).items():
            np.testing.assert_array_equal(doc[key], values)
        errors = doc['errors']
        require(errors.shape == (len(steps), 2, 2, 4, len(ids), 2)
                and np.isfinite(errors).all() and (errors >= 0).all(), 'Invalid measurements.')
        if replay:
            same_arrays(doc, replay/'errors.npz')
    scores = read(folder/'results.json')
    require(scores['subject'] == name and scores['benchmark'] == 'test', 'Changed score identity.')
    expected = {}
    for k, t, s, i, f in product(range(len(steps)), range(2), (2, 3), range(len(ids)), range(2)):
        metric = TARGETS[t]+'_'+SOURCES[s]
        expected[metric, f'scene-{ids[i]}', steps[k], ('continue', 'turn')[f]] = errors[k, 1, t, s, i, f]
    for row in scores['values']:
        key = row['metric'], row['case'], row['group']['update'], row['group']['future']
        require(expected.pop(key, None) == row['value'], 'Missing, duplicate or changed score.')
    require(not expected, 'Incomplete scores.')
    if replay:
        other = read(replay/'results.json')
        for record in (scores, other):
            record.pop('produced')
        require(other == scores, 'Changed replay scores.')
    return errors


@torch.no_grad()
def collect(directory, parent=None, quick=False, replay=None, access=None, refit=False):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    profile = 'quick' if quick else 'six'
    seeds = SEEDS[profile]
    steps = (0, 2, 4, 8) if quick else (0, 8, 32, 64, 128, 256, 512, 687)
    runs, original = products(directory), products(parent) if parent else {}
    repeat = products(replay) if replay else {}
    require(len(runs) == 1+4*len(seeds)**2 and (not parent or original.keys() == runs.keys()), 'Wrong grid inventory.')
    data = runs['datasets/plumes', '']
    check_data(data, profile, None)
    if replay:
        require(read(directory/'products.json')['project_id'] == read(replay/'products.json')['project_id']
                and repeat.keys() == runs.keys() and {p.name for p in runs.values()}.isdisjoint(
                    p.name for p in repeat.values()), 'Expected fresh replay runs of this study.')
    for reference in (original, repeat):
        if reference:
            for split in ('train', 'validation', 'test'):
                with np.load(data/(split+'.npz')) as arrays:
                    same_arrays(arrays, reference['datasets/plumes', '']/(split+'.npz'))
    with np.load(data/'test.npz') as panel, np.load(data/'validation.npz') as calibration:
        ids = panel['ids']
        if refit:
            panels = dict(calibration), dict(panel)
    grid = np.empty((2, len(seeds), len(seeds), len(steps), 2, 2, 4, len(ids), 2))
    for a, i, j in product(range(2), range(len(seeds)), range(len(seeds))):
        name = f'{VIEWS[a]}-s{seeds[i]}-t{seeds[j]}'
        key = 'recipes/'+name, ''
        cfg = dict(seed=seeds[i], teacher_seed=seeds[j], stream=307 if quick else 97, objective=VIEWS[a])
        states = check_states(runs[key], original.get(key), repeat.get(key), steps, cfg)
        key = 'benchmarks/test', name
        grid[a, i, j] = check_scores(runs[key], name, ids, steps, repeat.get(key))
        if refit:
            recalculate(states, steps, grid[a, i, j], *panels)
    # Before training the forecast must be identical across all teacher seeds.
    for j in range(1, len(seeds)):
        np.testing.assert_array_equal(grid[:, :, j, 0], grid[:, :, 0, 0])
    if access:
        frozen, = products(access).values()
        with np.load(frozen/'errors.npz') as prior:
            for k, values in dict(ids=ids, seeds=seeds, views=VIEWS, widths=WIDTHS,
                                  targets=TARGETS, sources=SOURCES).items():
                np.testing.assert_array_equal(prior[k], values)
            np.testing.assert_allclose(grid[:, :, :, -1], prior['errors'], rtol=0, atol=1e-8)
    return grid.mean(-1).mean(-1)*100, seeds, steps


def main():
    import csv
    from timeline_effects import effects

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Timeline product export')
    parser.add_argument('--parent', type=Path, help='Teacher-start product export')
    parser.add_argument('table', type=Path, help='Destination CSV, must be new')
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--access', type=Path, help='Frozen command-access product export')
    parser.add_argument('--replay', type=Path, help='Independent replay product export')
    parser.add_argument('--refit', action='store_true', help='Independently recompute all probes with NumPy')
    args = parser.parse_args()
    if args.access and args.quick:
        parser.error('The frozen access study is available only for the six-seed grid.')
    scores, seeds, steps = collect(args.directory, args.parent, args.quick, args.replay, args.access, args.refit)
    rows, decisions = effects(scores, seeds, steps)
    with args.table.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(dict(seeds=seeds, steps=steps, replay=bool(args.replay),
                          parent=bool(args.parent), access=bool(args.access), refit=args.refit,
                          fits=2*len(seeds)**2, decisions=decisions), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
