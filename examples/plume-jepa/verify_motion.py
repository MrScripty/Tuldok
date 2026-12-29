"""Check every W41 forecast with a spatial interpolation kernel and independent readout fit."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from verify_constraints import FULL, forecasts, gradient, panel, products, require, simulate

METHODS = ('raw', 'along', 'across')
SCALES = np.arange(-16, 17)/16


def kernels(distance):
    """Cardinal trigonometric interpolation. Retain the unshifted alternating component."""
    i = np.arange(24)
    angle = (i-distance[:, None])*(np.pi/12)
    table = (1+(-1.)**i + 2*np.cos(angle[:, :, None]*np.arange(1, 12)).sum(axis=2))/24
    return table[:, (i[:, None]-i) % 24]


def displaced(field, motion, scale):
    x, y = (scale*motion).T
    return kernels(y) @ field @ kernels(x).transpose(0, 2, 1)


def cases(base, count):
    result, reference = {}, None
    for name, width in [('sharp', .5), ('ordinary', 1.)]:
        f, u = simulate(range(base, base+count), width)
        if reference is not None:
            np.testing.assert_array_equal(u, reference)
        reference = u
        result[name] = (torch.from_numpy(f[:, :, 8]).flatten(0, 1),
                        torch.from_numpy(u[:, :, 8:16]).flatten(0, 1),
                        f[:, :, 16].reshape(-1, 24, 24).astype('f8'))
    return result


def motions(actions):
    # Accumulate the two components separately in (column, row) order.
    vectors = actions.numpy().astype('f8').sum(axis=(1, 2, 3))/576
    return dict(along=vectors, across=vectors @ np.array([[0, 1], [-1, 0]]))


def loss(p, y):
    return (np.linalg.norm(p-y, axis=(1, 2))/np.linalg.norm(y, axis=(1, 2)))**2


def best_scale(field, y, direction):
    return min(SCALES, key=lambda a: (loss(displaced(field, direction, a), y).mean(), abs(a), -a))


def read_scores(file):
    rows = {}
    with file.open(newline='') as stream:
        for r in csv.DictReader(stream):
            key = r['arm'], int(r['seed']), r['domain'], r['method'], int(r['family']), int(r['future'])
            require(key not in rows, 'Duplicate prediction.')
            rows[key] = [float(r[k]) for k in ('coefficient', 'density', 'derived', 'learned')]
    return rows


@torch.no_grad()
def verify(source, output):
    weights = products(source)
    calibration = panel(weights['datasets/plumes', ''], 'validation', range(52_000_000, 52_000_032), 'ordinary')
    rows = read_scores(products(output)['steps/motion', '']/'motion.csv')
    fit = cases(76_000_000, 64)
    test = cases(77_000_000, 128)
    means = {}
    for seed in FULL:
        for arm in ('direct', 'jepa'):
            state = load_file(weights[f'recipes/{arm}-s{seed}', '']/'probes.safetensors')
            earlier, held = [forecasts(state, calibration, group) for group in (fit, test)]
            for name, (_, u, y) in test.items():
                tune = motions(fit[name][1])
                directions = motions(u)
                for method in METHODS:
                    prefix = arm, seed, name, method
                    scale = 0 if method == 'raw' else best_scale(earlier[name]['raw'], fit[name][2], tune[method])
                    field, learned = held[name]['raw'], held[name]['learned']
                    if scale:
                        field = displaced(field, directions[method], scale)
                        learned = displaced(learned, directions[method], scale)
                    target = gradient(y)
                    expected = np.column_stack([np.full(len(y), scale), loss(field, y),
                                                loss(gradient(field), target), loss(learned, target)])
                    raw = np.array([rows.pop((*prefix, i, j)) for i in range(77_000_000, 77_000_128) for j in (0, 1)])
                    np.testing.assert_allclose(raw, expected, rtol=1e-9, atol=1e-9, equal_nan=False)
                    means[prefix] = raw.mean(axis=0)
    require(not rows, 'Unexpected observations.')
    return means


def summarize(rows):
    for domain in ('sharp', 'ordinary'):
        print(domain)
        pair = []
        for arm in ('direct', 'jepa'):
            data = np.stack([[rows[arm, s, domain, m] for m in METHODS] for s in FULL])
            for method, readings in zip(METHODS, data.transpose(1, 0, 2), strict=True):
                print(arm, method, Counter(readings[:, 0].tolist()), readings.mean(axis=0)[1:])
            pair.append(data[:, :, 1])
        direct, jepa = pair
        gap, along, across = (jepa-direct).T
        for name, v in [('G', gap), ('J', jepa[:, 0]-jepa[:, 1]), ('D', direct[:, 0]-direct[:, 1]),
                        ('J-D', gap-along), ('R', gap-across), ('J-D-R', across-along),
                        ('2(J-D)-G', gap-2*along), ('remaining', along)]:
            half = 2.20098516009164*stdev(v)/len(v)**.5
            print(name, mean(v), mean(v)-half, mean(v)+half, 'positive', int(sum(v > 0)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('source', 'output', 'means'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    results = verify(args.source, args.output)
    with args.means.open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow('arm seed domain method coefficient density derived learned'.split())
        for pair, scores in results.items():
            writer.writerow([*pair, *scores])
    summarize(results)
