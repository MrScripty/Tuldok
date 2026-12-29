"""After the predictor swap, change only the intercept or recalibrate every coefficient."""
import csv
from pathlib import Path
import sys

import numpy as np
import torch

from exchange import forecast, load, panels, readout, score
from simulate import check, setup, simulate


def tests():
    previous = set()
    for start, count in [(61, 96), (62, 32), (63, 64), (67, 64), (68, 64), (69, 64), (70, 4)]:
        for family in range(start*10**6, start*10**6 + count):
            for width in ([1.] if start < 63 else [1., .5]):
                previous.add(setup(family, width)[0].astype('f4').tobytes())
    ids = range(71_000_000, 71_000_064)
    for domain, width in [('ordinary', 1.), ('sharp', .5)]:
        frames, actions = simulate(ids, width)
        check(ids, frames, actions, {})
        for frame in frames[:, 0, 0]:
            if frame.tobytes() in previous:
                raise ValueError('Repeated initial state.')
            previous.add(frame.tobytes())
        yield domain, ids, torch.from_numpy(frames[:, :, 8]).flatten(0, 1), \
            torch.from_numpy(actions[:, :, 8:16]).flatten(0, 1), torch.from_numpy(frames[:, :, 16]).double()


@torch.no_grad()
def control(folder, seed, calibration, test):
    scaled, original = load(folder/f'{seed}-scaled.safetensors')
    hybrid, _ = load(folder/f'{seed}-paired.safetensors')
    hybrid.context = scaled.context
    _, x, u, target = calibration
    features = hybrid(x, u, True)
    adjustment = target.mean() - forecast(features, original).mean()
    intercept = original[0], original[1] + adjustment
    refit = readout(features, target)
    for domain, ids, x, u, truth in test:
        features = hybrid(x, u, True)
        predictions = dict(scaled=forecast(scaled(x, u, True), original), original=forecast(features, original),
                           intercept=forecast(features, intercept), refit=forecast(features, refit))
        for i, family in enumerate(ids):
            for arm, predicted in predictions.items():
                midpoint = (predicted[i] - truth[i]).mean(0)
                centered = (midpoint - midpoint.mean()).square().sum() / (truth[i].square().sum()/2)
                yield dict(seed=seed, domain=domain, family=family, arm=arm, adjustment=adjustment.item(),
                           centered=centered.item(), **score(predicted[i], truth[i]))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    calibration, _, _ = panels(False)
    panel = list(tests())
    folder, out = Path('weights'), Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    with (out/'offset.csv').open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['seed', 'domain', 'family', 'arm', 'adjustment', 'centered',
                                                    'shared', 'response', 'total', 'density'], lineterminator='\n')
        writer.writeheader()
        for path in sorted(folder.glob('*-scaled.safetensors')):
            writer.writerows(control(folder, int(path.name.split('-')[0]), calibration, panel))
