"""Apply a multiplier learned on separate paired commands to a fixed plume density probe."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np
import torch

from command_response import networks, predict, response
from decode_density import check, require, simulate


def panel(start, n, seen):
    ids = np.arange(n)+start
    frames, actions = simulate(ids, .5)
    check(ids, frames, actions, seen)
    return (torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24).copy()),
            torch.from_numpy(actions[:, :, 8:16].reshape(-1, 8, 24, 24, 2).copy()),
            frames[:, :, 16].astype('f8'))


def differences(x):
    return (x[:, 0]-x[:, 1])/2


def factor(predicted, target):
    scale = (target**2).sum((2, 3)).mean(1)
    require((scale > 0).all(), 'No target energy.')
    x, y = (differences(a)/np.sqrt(scale[:, None, None]) for a in (predicted, target))
    require((x*x).sum() > 0, 'No predicted response.')
    weight = (x*y).sum()/(x*x).sum()
    expected = np.linalg.lstsq(x.reshape(-1, 1), y.ravel(), rcond=None)[0].item()
    np.testing.assert_allclose(weight, expected, rtol=1e-12, atol=1e-12)
    return max(0., weight)


def rescale(fields, weight):
    middle = fields.mean(1)
    change = weight*differences(fields)
    return np.stack([middle+change, middle-change], axis=1)


def metrics(prediction, truth):
    shared, error, gain = response(*(x.reshape(-1, 24, 24) for x in (prediction, truth)))
    actual = differences(truth)
    orthogonal = differences(prediction)-actual*gain[:, None, None]
    scale = (truth**2).sum((2, 3)).mean(1)
    along = (gain-1)**2*(actual**2).sum((1, 2))/scale
    across = (orthogonal**2).sum((1, 2))/scale
    np.testing.assert_allclose(along+across, error, rtol=1e-12, atol=1e-12)
    losses = np.sqrt(((prediction-truth)**2).sum((2, 3))/(truth**2).sum((2, 3)))
    return losses[:, 0], losses[:, 1], shared, along, across, gain


@torch.no_grad()
def rows(directory, decoded):
    seen = {}
    calibration, test = panel(59_000_000, 32, seen), panel(60_000_000, 64, seen)
    with np.load(decoded/'weights.npz') as weights:
        for cohort, seed, arm, model in networks(directory, decoded):
            w = weights[f'{arm}-s{seed}/after/quadratic']

            def forecast(x, u):
                features = model(x, u, True).movedim(1, -1).double().numpy()
                return predict(features, w).reshape(-1, 2, 24, 24)

            weight = factor(forecast(*calibration[:2]), calibration[2])
            original = forecast(*test[:2])
            corrected = rescale(original, weight)
            np.testing.assert_allclose(original.mean(1), corrected.mean(1), atol=1e-12, rtol=1e-12)
            for kind, field in [('original', original), ('scaled', corrected)]:
                for i, row in enumerate(zip(*metrics(field, test[2]), strict=True)):
                    yield [cohort, seed, arm, kind, 60_000_000+i, weight, *row]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('decoded', type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['cohort', 'seed', 'arm', 'method', 'family', 'multiplier', 'continue', 'turn', 'shared',
                     'along', 'across', 'gain'])
    writer.writerows(rows(args.outputs, args.decoded))
