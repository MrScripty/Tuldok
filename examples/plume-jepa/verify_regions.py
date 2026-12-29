"""Verify saved region scores with CPU inference and a NumPy decomposition."""
import argparse
import csv
import hashlib
from pathlib import Path
import statistics

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS
from tuldok_project.uncertainty import paired_t_margin
from verify import JEPA, products, read, require
from verify_readouts import gradient, simulate

PANELS = [('sharp', 81_000_000, .5), ('ordinary', 81_000_000, 1.), ('prior', 80_000_000, .5)]
NAMES = ('front', 'core', 'background')
MEASURES = ('sites', 'signal', 'raw', 'optimal')


def check(a, b):
    np.testing.assert_allclose(a, b, rtol=1e-8, atol=1e-8, equal_nan=False)


def starts(training):
    seen = set()
    for runs in training.values():
        for (name, _), path in runs.items():
            if name.startswith('datasets/'):
                meta = read(path/'scenes.json')
                for key in ('initial_sha256', 'ordinary', 'sharp'):
                    seen.update(meta.get(key, {}).values())
    require(seen, 'No initial fields in source data.')
    return seen


def masks(y, cut):
    peak = y.max((2, 3), keepdims=True)
    g = gradient(y.reshape(-1, 24, 24)).reshape(y.shape)
    edge = (g/g.max((2, 3), keepdims=True)).max(1) >= cut
    core = ~edge & ((y/peak).max(1) >= .25)
    return np.stack([edge, core, ~(edge | core)], axis=1)


def contributions(pred, truth, groups):
    # Unit vector projection independently of the multiplier in the study step.
    y, x = [(pair[:, 0]-pair[:, 1]).reshape(len(pair), -1)/2 for pair in (truth, pred)]
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    direction = x/np.where(norm == 0, 1., norm)
    best = direction*np.maximum(0., (direction*y).sum(1, keepdims=True))
    scale = (truth*truth).sum((1, 2, 3))[:, None]/2
    terms = np.stack([np.ones_like(y), y*y/scale, (x-y)**2/scale, (best-y)**2/scale], axis=2)
    regional = groups.reshape(len(x), 3, -1) @ terms
    check(regional.sum(1), terms.sum(1))
    return regional


def records(path):
    data = {}
    with path.open() as stream:
        for r in csv.DictReader(stream):
            key = (r['cohort'], r['arm'], int(r['seed']), r['panel'], float(r['cut']),
                   int(r['family']), NAMES.index(r['region']))
            require(key not in data, 'Duplicate region.')
            data[key] = [float(r[k]) for k in MEASURES]
    return data


def reference(output):
    paths = products(output)
    original = {}
    with (paths['steps/strength', '']/'strength.csv').open() as stream:
        for r in csv.DictReader(stream):
            if float(r['strength']) == 1:
                key = r['cohort'], r['arm'], int(r['seed']), int(r['family'])
                require(key not in original, 'Duplicate steering reference.')
                original[key] = float(r['response'])
    return original


@torch.no_grad()
def verify(six, twelve, output, prior):
    data = records(products(output)['steps/regions', '']/'regions.csv')
    original = reference(prior) if prior else None
    training = {'six': products(six), 'twelve': products(twelve)}
    seen = starts(training)
    result = {}
    for panel, start, width in PANELS:
        ids = range(start, start+128)
        frames, commands = simulate(ids, width)
        for initial in frames[:, 0, 0]:
            digest = hashlib.sha256(initial.tobytes()).hexdigest()
            require(digest not in seen, 'Initial field overlaps a source or another panel.')
            seen.add(digest)
        x = torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24))
        u = torch.from_numpy(commands[:, :, 8:16].reshape(-1, 8, 24, 24, 2))
        y = frames[:, :, 16].astype('f8')
        selections = {cut: masks(y, cut) for cut in (.4, .5, .6)}
        for cohort, seeds in COHORTS.items():
            for seed in seeds:
                for arm in ('direct', 'jepa'):
                    state = load_file(training[cohort][f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                    model = JEPA(16).eval()
                    model.load_state_dict({k: state[k] for k in model.state_dict()})
                    h = model(x, u, True).numpy().astype('f8')
                    pred = np.einsum('bcyx,c->byx', h, state['density'].numpy())+state['density_bias'].item()
                    key = cohort, arm, seed, panel
                    for cut, groups in selections.items():
                        expected = contributions(pred.reshape(y.shape), y, groups)
                        saved = np.zeros_like(expected)
                        for i, scene in enumerate(ids):
                            for j in range(3):
                                if expected[i, j, 0]:
                                    saved[i, j] = data.pop((*key, cut, scene, j))
                        check(saved, expected)
                        if panel == 'prior' and cut == .5 and original is not None:
                            check(saved[:, :, 2].sum(1), [original.pop((cohort, arm, seed, i)) for i in ids])
                        result[(*key, cut)] = saved
    require(not data and not original, 'Unexpected records.')
    return result


def contrasts(direct, jepa):
    check(jepa[:, :, :2], direct[:, :, :2])
    error = jepa[:, :, 3]-direct[:, :, 3]
    total, front = error.sum(1), error[:, 0]
    energy = direct[:, :, 1]
    fraction = energy/energy.sum(1, keepdims=True)
    rows = dict(gap=total, majority=front-total/2, enrichment=front-fraction[:, 0]*total)
    # Exploratory after the main decision. Positive values mean scaling shrank the gap.
    raw = jepa[:, :, 2]-direct[:, :, 2]
    rows['raw'] = raw.sum(1)
    rows['raw_enrichment'] = raw[:, 0]-fraction[:, 0]*raw.sum(1)
    rows['removed'] = raw.sum(1)-total
    for i, name in enumerate(NAMES):
        rows[name] = error[:, i]
        rows[name+'_area'] = direct[:, i, 0]/direct[:, :, 0].sum(1)
        rows[name+'_energy'] = fraction[:, i]
        rows[name+'_raw'] = raw[:, i]
        rows[name+'_removed'] = raw[:, i]-error[:, i]
        for arm, estimate in [('direct', direct), ('jepa', jepa)]:
            rows[name+'_gain_'+arm] = estimate[:, i, 2]-estimate[:, i, 3]
        rows[name+'_direct'] = direct[:, i, 3]
        rows[name+'_jepa'] = jepa[:, i, 3]
    return {k: v.mean() for k, v in rows.items()}


def summarize(result, path):
    fits = []
    decisions = []
    for panel, _, _ in PANELS:
        for cut in (.5, .4, .6):
            for cohort, seeds in COHORTS.items():
                rows = []
                for seed in seeds:
                    row = contrasts(*(result[cohort, a, seed, panel, cut] for a in ('direct', 'jepa')))
                    rows.append(row)
                    fits.append(dict(panel=panel, cut=cut, cohort=cohort, seed=seed, **row))
                print(panel, cut, cohort)
                for k in rows[0]:
                    data = [r[k] for r in rows]
                    mean = statistics.mean(data)
                    half = paired_t_margin(statistics.stdev(data)/len(data)**.5, len(data))
                    print(f'{k:19} {mean: .7f} [{mean-half: .7f}, {mean+half: .7f}] {sum(x>0 for x in data)}')
                    if panel == 'sharp' and cut == .5 and k in ('gap', 'majority', 'enrichment'):
                        decisions.append(mean-half > 0)
    print('Planned conjunction:', len(decisions) == 6 and all(decisions))
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(fits[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(fits)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('six', 'twelve', 'output', 'means'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--prior', type=Path, help='also compare with the W43 steering export')
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    summarize(verify(args.six, args.twelve, args.output, args.prior), args.means)
