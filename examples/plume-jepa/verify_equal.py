"""Verify each common displacement using independent ridge readouts and Fourier translation."""
import argparse
import csv
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS
from verify import JEPA, error, products, require
from verify_constraints import close, design, gradient, panel
from verify_readouts import simulate

SCALES = {'raw': 0., 'short': 41/192, 'long': 7/24}
METRICS = ('density', 'derived', 'learned')


def reconstruct(state, calibration, test):
    model = JEPA(16).eval()
    model.load_state_dict({key: state[key] for key in model.state_dict()})
    x, _ = design(model, calibration, False)
    z, _ = design(model, test, False)
    targets = np.stack((calibration[2].ravel(), gradient(calibration[2]).ravel()), axis=1)
    coefficients = np.linalg.lstsq(np.vstack([x, .1*np.eye(16, 17)]),
                                   np.vstack([targets, np.zeros((16, 2))]), rcond=None)[0]
    for j, name in enumerate(('density', 'magnitude')):
        close(coefficients[:-1, j], state[name].numpy())
        close(coefficients[-1, j], state[name+'_bias'].item())
    return (z @ coefficients).T.reshape(2, *test[2].shape)


def translated(predictions, commands, scale):
    dx, dy = commands.numpy().astype('f8').sum((1, 2, 3)).T * (scale/576)
    frequencies = np.fft.fftfreq(24)
    frequencies[12] = 0
    angles = dx[:, None, None]*frequencies + dy[:, None, None]*frequencies[:, None]
    return np.fft.ifft2(np.fft.fft2(predictions)*np.exp(-2j*np.pi*angles)).real


@torch.no_grad()
def verify(six, twelve, output):
    rows = {}
    with (products(output)['steps/equal', '']/'equal.csv').open(newline='') as source:
        for r in csv.DictReader(source):
            key = r['cohort'], r['arm'], int(r['seed']), r['shift'], int(r['family']), int(r['future'])
            require(key not in rows, 'Repeated observation.')
            rows[key] = [float(r[k]) for k in METRICS]
    families = range(79_000_000, 79_000_128)
    frames, actions = simulate(families, .5)
    x = torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24))
    u = torch.from_numpy(actions[:, :, 8:16].reshape(-1, 8, 24, 24, 2))
    y = frames[:, :, 16].reshape(-1, 24, 24).astype('f8')
    target = gradient(y)
    results = {}
    for cohort, directory, dataset, split, start in [('six', six, 'panel', 'train', 4_000_000),
                                                      ('twelve', twelve, 'plumes', 'validation', 7_000_000)]:
        runs = products(directory)
        ids = range(start, start+32)
        train = panel(runs['datasets/'+dataset, ''], split, ids, 'ordinary')
        for seed in COHORTS[cohort]:
            for arm in ('direct', 'jepa'):
                state = load_file(runs[f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                np.testing.assert_array_equal(state['calibration'].numpy(), ids)
                forecasts = reconstruct(state, train, (x, u, y))
                for shift, scale in SCALES.items():
                    key = cohort, arm, seed, shift
                    density, learned = translated(forecasts, u, scale)
                    expected = np.column_stack([error(density, y), error(gradient(density), target),
                                                error(learned, target)])
                    actual = np.array([rows.pop((*key, i, j)) for i in families for j in (0, 1)])
                    close(actual, expected)
                    results[key] = actual.reshape(len(families), 2, 3).mean(axis=1).mean(axis=0)
    require(not rows, 'Unexpected observations.')
    return results


def contrast(name, values):
    points = 100*values
    center = mean(points)
    half = {6: 2.5705818356363155, 12: 2.20098516009164}[len(points)]*stdev(points)/len(points)**.5
    print(f'{name:20s} {center:7.3f} [{center-half:7.3f}, {center+half:7.3f}] positive {sum(points>0)}')


def report(results):
    for cohort, seeds in COHORTS.items():
        print(cohort)
        scores = {}
        for arm in ('direct', 'jepa'):
            for shift in SCALES:
                a = np.stack([results[cohort, arm, seed, shift] for seed in seeds])
                scores[arm, shift] = a
                print(arm, shift, np.round(100*a.mean(axis=0), 4))
        gaps = {s: scores['jepa', s]-scores['direct', s] for s in SCALES}
        unequal = gaps['raw'][:, 0] - (scores['jepa', 'long']-scores['direct', 'short'])[:, 0]
        contrast('unequal reduction', unequal)
        for shift, gap in gaps.items():
            print(shift)
            for k, values in zip(METRICS, gap.T, strict=True):
                contrast(k+' gap', values)
            contrast('swing', gap[:, 1]-gap[:, 2])
            if shift != 'raw':
                for arm in ('direct', 'jepa'):
                    contrast(arm+' gain', (scores[arm, 'raw']-scores[arm, shift])[:, 0])
                gain = (gaps['raw']-gap)[:, 0]
                contrast('extra JEPA gain', gain)
                contrast('unequal minus equal', unequal-gain)
        for arm in ('direct', 'jepa'):
            contrast(arm+' longer gain', (scores[arm, 'short']-scores[arm, 'long'])[:, 0])
        contrast('interaction', (gaps['short']-gaps['long'])[:, 0])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('six', 'twelve', 'export', 'means'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    results = verify(args.six, args.twelve, args.export)
    with args.means.open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['cohort', 'arm', 'seed', 'shift', *METRICS])
        for key, scores in results.items():
            writer.writerow([*key, *scores])
    report(results)
