"""Recalculate the four feature probes from original study products and an analysis export."""
import argparse
import csv
from itertools import product
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from prepare_teacher import COHORTS
from verify import JEPA, error, products, read, require
from verify_components import features, gradient, solve

VIEWS = ('jepa', 'center')
SEEDS = COHORTS['six']
WIDTHS = ('ordinary', 'sharp')
METRICS = ('field', 'raw')
SOURCES = ('context', 'zero', 'pooled', 'forecast')


def close(actual, expected):
    require(np.isfinite(actual).all() and np.isfinite(expected).all(), 'Nonfinite observations.')
    np.testing.assert_allclose(actual, expected, atol=1e-8, rtol=0)


def design(model, data, width):
    x, truth = features(model, data, width)
    zeros, _ = features(model, dict(data, actions=np.zeros_like(data['actions'])), width)
    frame = data[width][:, :, 0].reshape(-1, 1, 24, 24)
    context = model.context(torch.from_numpy(frame)).permute(0, 2, 3, 1)
    start = torch.nn.functional.layer_norm(context, [16]).numpy().astype('f8')
    paired = (x[::2]+x[1::2])/2
    return [start, zeros, np.repeat(paired.astype('f4').astype('f8'), 2, axis=0), x], truth


def check_fit(observed, state, calibration, test, history):
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    train, target = design(model, calibration, 'ordinary')
    params = [solve(x, target) for x in train]
    original = {}
    for r in read(history/'results.json')['values']:
        key = r['metric'], r['case'], r['group']['future']
        require(key not in original, 'Repeated score.')
        original[key] = r['value']
    for w, width in enumerate(WIDTHS):
        panels, density = design(model, test, width)
        for m, target in enumerate((density, np.hypot(*gradient(density)))):
            for k, x in enumerate(panels):
                y = x @ params[k][:-1, m] + params[k][-1, m]
                close(observed[w, m, k], error(y, target).reshape(64, 2))
            close(observed[w, m, -1], [[original[width+'_'+METRICS[m], f'scene-{i}', future]
                                        for future in ('continue', 'turn')] for i in test['ids']])


def check_summaries(folder, grid):
    expected = {}
    for a, i, j, w, m in product(range(2), range(6), range(6), range(2), range(2)):
        key = VIEWS[a], SEEDS[i], SEEDS[j], WIDTHS[w], METRICS[m]
        expected[key] = grid[a, i, j, w, m].reshape(4, -1).mean(1)*100
    with (folder/'cells.csv').open() as f:
        pending = expected.copy()
        for r in csv.DictReader(f):
            key = r['view'], int(r['student']), int(r['teacher']), r['width'], r['target']
            close([float(r[k]) for k in SOURCES], pending.pop(key))
        require(not pending, 'Missing cells.')
    controls = ['zero', 'pooled']
    keys = set(product(VIEWS, WIDTHS, (*METRICS, 'field_minus_raw'), ['', *map(str, SEEDS)], controls))
    with (folder/'effects.csv').open() as f:
        for r in csv.DictReader(f):
            view, width, target, omit, control = (r[k] for k in ('view', 'width', 'target', 'omit', 'control'))
            keys.remove((view, width, target, omit, control))
            keep = [s for s in SEEDS if str(s) != omit]
            def penalty(metric):
                return np.mean([expected[view, s, t, width, metric]-expected[view, s, s, width, metric]
                                for s in keep for t in keep if s != t], axis=0)
            p = penalty(target) if target in METRICS else penalty('field')-penalty('raw')
            middle = p[SOURCES.index(control)]
            close([float(r[k]) for k in ('total', 'context', 'middle', 'command')],
                  [p[-1], p[0], middle-p[0], p[-1]-middle])
    require(not keys, 'Missing effects.')


@torch.no_grad()
def verify(source, export):
    torch.set_num_threads(1)
    runs = products(source)
    folder = products(export)['steps/access', '']
    data = runs['datasets/plumes', '']
    with np.load(data/'validation.npz') as calibration, np.load(data/'test.npz') as test, \
            np.load(folder/'errors.npz') as saved:
        for k, expected in dict(ids=test['ids'], views=VIEWS, seeds=SEEDS, widths=WIDTHS,
                                targets=METRICS, sources=SOURCES).items():
            np.testing.assert_array_equal(saved[k], expected)
        grid = saved['errors']
        require(grid.shape == (2, 6, 6, 2, 2, 4, 64, 2), 'Incomplete teacher grid.')
        panels = dict(calibration), dict(test)
        for a, i, j in product(range(2), range(6), range(6)):
            name = f'{VIEWS[a]}-s{SEEDS[i]}-t{SEEDS[j]}'
            state = load_file(runs['recipes/'+name, '']/'probe.safetensors')
            check_fit(grid[a, i, j], state, *panels, runs['benchmarks/test', name])
    check_summaries(folder, grid)
    print(grid.size, 'errors verified, including', grid.size//4, 'original forecasts')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('export', type=Path)
    verify(**vars(parser.parse_args()))
