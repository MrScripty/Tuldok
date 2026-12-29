"""Check W55 exports against source models and a real-valued trigonometric projection."""
import argparse
import csv
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS, JEPA, products, require
from simulate import simulate
from verify_readouts import close, gradient


def basis():
    i, j = np.indices((24, 24)).reshape(2, -1)
    vectors = []
    for u in range(7):
        for v in range(-6, 7):
            if (u or v > 0) and u*u+v*v <= 36:
                angle = (u*i+v*j)*np.pi/12
                vectors.extend((np.sin(angle), np.cos(angle)))
    waves = np.array(vectors)*np.sqrt(2)/24
    close(waves@waves.T, np.eye(112))
    return waves


def magnitude(field):
    return gradient(field.reshape(-1, 24, 24)).reshape(field.shape)


def reproduce(waves, fields, truth, route):
    target = magnitude(truth) if route == 'learned' else truth
    coefs = fields@waves.T
    norms = np.linalg.norm(coefs, axis=2, keepdims=True)
    require(np.all(norms > 0), 'Undefined donor direction.')
    directions = coefs/norms
    scales = [max(0., np.linalg.lstsq(c[:64].reshape(-1, 1), (target[:64]@waves.T).ravel(), rcond=None)[0].item())
              for c in coefs]
    variants = []
    for new in (coefs, directions[::-1]*norms, directions*norms[::-1], coefs*np.asarray(scales)[:, None, None]):
        variants.append(fields[:, 64:]+(new[:, 64:]-coefs[:, 64:])@waves)
    predictions = np.array(variants)
    if route == 'via_density':
        predictions, target = magnitude(predictions), magnitude(target)
    errors = np.sqrt(np.sum((predictions-target[64:])**2, axis=-1)/np.sum(target[64:]**2, axis=-1))
    return errors.reshape(4, 2, 64, 2), scales


def table(path, keys):
    with path.open() as handle:
        rows = list(csv.DictReader(handle))
    index = {tuple(row[k] for k in keys): row for row in rows}
    require(len(index) == len(rows), 'Duplicate report keys.')
    return index


def check_report(summary, rows, values, route, seeds, key):
    losing = int(route != 'learned')
    winning = 1-losing
    improvement = values[:, 0, losing, None]-values[:, :, losing]
    harm = values[:, :, winning]-values[:, 0, winning, None]
    gap = values[:, :, losing]-values[:, :, winning]
    contrasts = dict(gap=gap[:, 0], shape_first=improvement[:, 1], shape_last=harm[:, 1],
                     strength_first=improvement[:, 2], strength_last=harm[:, 2], remaining=gap[:, 3])
    for label, array in contrasts.items():
        close([float(row[label]) for row in rows], array)
        close(float(summary[label]), array.mean())
    for i, variant in enumerate(('raw', 'shape', 'strength', 'calibrated')):
        for j, arm in enumerate(('direct', 'jepa')):
            close(float(summary[variant+'_'+arm]), values[:, i, j].mean())

    def sufficient(i, keep):
        original = gap[keep, 0].mean()
        return original > 0 and improvement[keep, i].mean()*2 > original and harm[keep, i].mean()*2 > original

    all_fits = np.ones(len(seeds), dtype=bool)
    for col, name in [(1, 'shape'), (2, 'strength')]:
        require(summary[name+'_pass'] == str(sufficient(col, all_fits)), 'Incorrect component decision.')
        count = np.sum((improvement[:, col] > 0) & (harm[:, col] > 0))
        require(int(summary[name+'_positive']) == count, 'Incorrect seed count.')
    raw = gap[:, 0].mean()
    require(summary['retained'] == str(raw > 0 and 2*gap[:, 3].mean() >= raw), 'Incorrect calibration decision.')
    if key[1] == 'sharp':
        failed = [s for s in seeds if not sufficient(1, np.asarray(seeds) != s)]
        print(*key, 'pattern fails without', failed, 'raw winners', int(sum(gap[:, 0] > 0)), 'of', len(seeds))


def check_floor(predictions, truth, errors, width, cohort, seeds):
    """Post hoc control. Does enforcing nonnegative magnitude remove the gap?"""
    target = magnitude(truth[64:])
    energy = (target**2).sum(-1)
    clipped = []
    for side, arm in enumerate(('direct', 'jepa')):
        values = np.stack([predictions[f'{width}/{cohort}/{s}/{arm}/magnitude'][32:] for s in seeds])
        x = values.reshape(len(seeds), 128, 576)
        fraction = (x < 0).mean()
        scores = np.sqrt(((np.maximum(x, 0)-target)**2).sum(-1)/energy)
        before = errors[f'{cohort}/{width}/learned'][:, 0, side].reshape(len(seeds), 128)
        removed = np.where(x < 0, x*x-2*x*target, 0).sum(-1)/energy
        close(scores**2, before**2-removed)
        clipped.append(scores.mean(-1))
        print(cohort, width, arm, 'negative, original, clipped', fraction, before.mean(), scores.mean())
    print('Clipped direct minus JEPA', np.mean(clipped[0]-clipped[1]))


@torch.no_grad()
def verify(directory, six, twelve):
    torch.set_num_threads(1)
    waves = basis()
    output = products(directory)
    report = output['steps/exchange', '']
    keys = ('cohort', 'width', 'route')
    summary = table(report/'summary.csv', keys)
    fits = table(report/'fits.csv', (*keys, 'seed'))
    ids = list(range(91000000, 91000032))+list(range(92000000, 92000064))
    count = 0
    with (np.load(output['steps/predict', '']/'forecasts.npz') as predictions,
          np.load(report/'errors.npz') as errors):
        np.testing.assert_array_equal(predictions['ids'], ids)
        np.testing.assert_array_equal(errors['ids'], ids[32:])
        for cohort, origin in [('six', six), ('twelve', twelve)]:
            source = products(origin)
            seeds = COHORTS[cohort]
            for a in (predictions, errors):
                np.testing.assert_array_equal(a[cohort], seeds)
            for width, factor in [('ordinary', 1.), ('sharp', .5)]:
                frames, commands = simulate(ids, factor)
                truth = frames[:, :, 16].astype('f8').reshape(-1, 576)
                close(predictions[width].reshape(-1, 576), truth)
                x = torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24))
                u = torch.from_numpy(commands[:, :, 8:16].reshape(-1, 8, 24, 24, 2))
                panels = {route: [] for route in ('density', 'via_density', 'learned')}
                for index, seed in enumerate(seeds):
                    fields = {'density': [], 'magnitude': []}
                    for arm in ('direct', 'jepa'):
                        state = load_file(source[f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                        model = JEPA(16).eval()
                        model.load_state_dict({k: state[k] for k in model.state_dict()})
                        features = model(x, u, True).numpy().astype('f8')
                        for name in fields:
                            pred = np.einsum('nchw,c->nhw', features, state[name].numpy())+state[name+'_bias'].item()
                            close(predictions[f'{width}/{cohort}/{seed}/{arm}/{name}'].reshape(pred.shape), pred)
                            fields[name].append(pred.reshape(-1, 576))
                    for route, panel in panels.items():
                        name = 'magnitude' if route == 'learned' else 'density'
                        row = fits[cohort, width, route, str(seed)]
                        expected, scales = reproduce(waves, np.array(fields[name]), truth, route)
                        close([float(row[a+'_scale']) for a in ('direct', 'jepa')], scales)
                        close(errors[f'{cohort}/{width}/{route}'][index], expected)
                        panel.append(expected.reshape(4, 2, -1).mean(-1))
                        count += expected.size
                check_floor(predictions, truth, errors, width, cohort, seeds)
                for route, panel in panels.items():
                    key = (cohort, width, route)
                    rows = [fits.pop((*key, str(seed))) for seed in seeds]
                    check_report(summary.pop(key), rows, np.stack(panel), route, seeds, key)
    require(not fits and not summary, 'Unexpected scores.')
    print('Verified', count, 'individual errors.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('directory', 'six', 'twelve'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    verify(args.directory, args.six, args.twelve)
