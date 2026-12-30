"""Frozen linear probes on the paired teacher-start grid. No optimization of network weights."""
import csv
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from fit_readouts import gradient
from jepa import JEPA, normalize, readout

SOURCES = ('context', 'zero', 'pooled', 'forecast')
VIEWS = ('jepa', 'center')
TARGETS = ('field', 'raw')
WIDTHS = ('ordinary', 'sharp')


def features(model, panel, width):
    pair = torch.from_numpy(panel[width])
    if not torch.equal(pair[:, 0, 0], pair[:, 1, 0]):
        raise ValueError('Expected one starting frame per family.')
    start, end = pair.flatten(0, 1).unbind(1)
    commands = torch.from_numpy(panel['actions']).flatten(0, 1)
    forecast = model(start, commands, True)
    pooled = forecast.unflatten(0, (-1, 2)).mean(1).repeat_interleave(2, dim=0)
    context = normalize(model.context(start[:, None]))
    return (context, model(start, commands, False), pooled, forecast), (end.double(), gradient(end.double()))


def errors(model, calibration, test):
    sources, targets = features(model, calibration, 'ordinary')
    probes = [[readout(x, y) for y in targets] for x in sources]
    result = np.empty((2, 2, 4, len(test['ids']), 2))
    for w, width in enumerate(WIDTHS):
        sources, targets = features(model, test, width)
        for s, source in enumerate(sources):
            x = source.movedim(1, -1).double()
            for t, target in enumerate(targets):
                coef, intercept = probes[s][t]
                residual = x @ coef + intercept - target
                relative = residual.norm(dim=(-2, -1))/target.norm(dim=(-2, -1))
                result[w, t, s] = relative.reshape(-1, 2).numpy()
    if not np.isfinite(result).all():
        raise ValueError('Nonfinite relative errors.')
    return result


def penalty(grid):
    """Student by teacher by feature source. Compare each row with its own matched start."""
    n = len(grid)
    if grid.shape != (n, n, len(SOURCES)) or n < 2 or not np.isfinite(grid).all():
        raise ValueError('Expected a complete square grid with at least two seeds.')
    other = grid[~np.eye(n, dtype=bool)].reshape(n, n-1, -1)
    return (other.mean(1) - grid[np.arange(n), np.arange(n)]).mean(0)


def effects(values, seeds, writer):
    for a, view in enumerate(VIEWS):
        for w, width in enumerate(WIDTHS):
            grid = values[a, :, :, w]
            for target, scores in zip((*TARGETS, 'field_minus_raw'),
                                      (grid[:, :, 0], grid[:, :, 1], grid[:, :, 0]-grid[:, :, 1]), strict=True):
                for skip in [None, *seeds]:
                    keep = [i for i, seed in enumerate(seeds) if seed != skip]
                    context, zero, pooled, forecast = penalty(scores[keep][:, keep])
                    for control, middle in [('zero', zero), ('pooled', pooled)]:
                        writer.writerow([view, width, target, skip, control, forecast, context,
                                         middle-context, forecast-middle])


@torch.no_grad()
def run(frozen, out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(exist_ok=True)
    seeds = json.loads((frozen/'seeds.json').read_bytes())
    with np.load(frozen/'validation.npz') as data:
        calibration = dict(data)
    with np.load(frozen/'test.npz') as data:
        test = dict(data)
    grid = np.empty((len(VIEWS), len(seeds), len(seeds), 2, 2, 4, len(test['ids']), 2))
    with (out/'cells.csv').open('w', newline='') as f:
        table = csv.writer(f)
        table.writerow(['view', 'student', 'teacher', 'width', 'target', *SOURCES])
        for a, i, j in product(range(len(VIEWS)), range(len(seeds)), range(len(seeds))):
            view, s, t = VIEWS[a], seeds[i], seeds[j]
            state = load_file(frozen/f'{view}-s{s}-t{t}.safetensors')
            np.testing.assert_array_equal(state['calibration'].numpy(), calibration['ids'])
            model = JEPA(16).eval()
            model.load_state_dict({k: state[k] for k in model.state_dict()})
            grid[a, i, j] = errors(model, calibration, test)
            for w, width in enumerate(WIDTHS):
                for m, target in enumerate(TARGETS):
                    table.writerow([view, s, t, width, target, *grid[a, i, j, w, m].mean(-1).mean(-1)*100])
    np.savez(out/'errors.npz', ids=test['ids'], seeds=seeds, views=VIEWS, widths=WIDTHS,
             targets=TARGETS, sources=SOURCES, errors=grid)
    with (out/'effects.csv').open('w', newline='') as f:
        table = csv.writer(f)
        table.writerow(['view', 'width', 'target', 'omit', 'control', 'total', 'context', 'middle', 'command'])
        effects(grid.mean(-1).mean(-1)*100, seeds, table)


if __name__ == '__main__':
    run(*map(Path, sys.argv[1:]))
