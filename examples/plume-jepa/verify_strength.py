"""Recompute paired fields, circular motion and pixel response independently of the trainer probes."""
import argparse
import csv
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from spatial_access import COHORTS
from verify import JEPA, products, require
from verify_readouts import close, panel, simulate
from simulate import setup

FAMILIES = range(80_000_000, 80_000_128)
STRENGTHS = np.arange(5)/4
COLUMNS = ('selected truth transverse concentration predicted lateral minimum '
           'clipped clipped_lateral clipped_min gain response').split()


def advance(field, command):
    # Accumulate inflow from adjacent cells and explicit outflow separately.
    diffusion = field*(.015+.03*field/(1+field))
    out = field-4*diffusion
    for axis, velocity in [(-1, command[..., 0]), (-2, command[..., 1])]:
        outgoing = velocity.clip(min=0)*field
        incoming = np.roll((-velocity).clip(min=0)*field, -1, axis)
        out += np.roll(outgoing, 1, axis)-outgoing + incoming-np.roll(incoming, 1, axis)
        out += np.roll(diffusion, 1, axis)+np.roll(diffusion, -1, axis)
    return out


def motion(fields, direction):
    f = np.fft.fft2(fields)[:, :, [0, 1], [1, 0]]
    mass = np.abs(fields).sum((-2, -1), keepdims=False)[:, :, None]
    quality = (abs(f)/np.where(mass, mass, 1.)).min((1, 2))
    angle = np.angle(f[:, 1]*f[:, 0].conj())
    half = angle*6/np.pi
    half[(quality < .000001) | (np.pi-abs(angle).max(1) <= 1e-12)] = np.nan
    return [(direction*half).sum(1), direction[:, 0]*half[:, 1]-direction[:, 1]*half[:, 0], quality]


def scenes():
    full, commands = simulate(FAMILIES, .5)
    initial, control = map(np.stack, zip(*(setup(i, .5) for i in FAMILIES), strict=True))
    observed = initial
    for t in range(8):
        observed = advance(observed, control[:, 1, t])
    np.testing.assert_array_equal(observed.astype('f4'), full[:, 0, 8])
    winds = control[:, :, 8:16]
    steering = winds.mean((3, 4), keepdims=True)
    direction = steering[:, 0, :, 0, 0].sum(1)
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    selected = motion(full[:, :, 8].astype('f8'), direction)[2] >= .15
    x = torch.from_numpy(full[:, :, 8]).flatten(0, 1)
    for strength in STRENGTHS:
        changed = winds-(1-strength)*steering
        if strength == 0:
            # Require a genuinely identical control including signed zeros.
            close(changed[:, 0], changed[:, 1])
            changed = np.repeat(changed.mean(1, keepdims=True), 2, axis=1)
        y = np.repeat(observed[:, None], 2, axis=1)
        for t in range(8):
            y = advance(y, changed[:, :, t])
        u, y = changed.astype('f4'), y.astype('f4')
        if strength == 1:
            np.testing.assert_array_equal(u, commands[:, :, 8:16])
            np.testing.assert_array_equal(y, full[:, :, 16])
        yield x, torch.from_numpy(u).flatten(0, 1), y.astype('f8'), direction, selected


def readout(model, calibration):
    x, u, y = calibration
    h = model(x, u, True).movedim(1, -1).numpy().reshape(-1, 16).astype('f8')
    a = np.vstack([np.column_stack([h, np.ones(len(h))]), .1*np.eye(16, 17)])
    return np.linalg.lstsq(a, np.r_[y.ravel(), np.zeros(16)], rcond=None)[0]


def scores(model, w, scene, strength):
    x, u, y, direction, selected = scene
    h = model(x, u, True).movedim(1, -1).double().numpy()
    p = (h@w[:-1]+w[-1]).reshape(y.shape)
    delta, actual = [(v[:, 0]-v[:, 1]).reshape(len(y), -1)/2 for v in (p, y)]
    oracle = None
    if strength:
        lengths = np.linalg.norm(delta, axis=1)/np.linalg.norm(actual, axis=1)
        corrected = delta/lengths[:, None]
        cosine = np.einsum('ij,ij->i', corrected, actual)/(actual**2).sum(1)
        matched = ((corrected-actual)**2).sum(1)/((y**2).sum((1, 2, 3))/2)
        dot = (delta*actual).sum(1)
        gain = dot/(actual**2).sum(1)
        best = np.maximum(dot/(delta**2).sum(1), 0)
        optimal = ((delta*best[:, None]-actual)**2).sum(1)/((y**2).sum((1, 2, 3))/2)
        energy = (actual**2).sum(1)/((y**2).sum((1, 2, 3))/2)
        close(optimal, energy*(1-np.maximum(cosine, 0)**2))
        require(np.isfinite(gain).all(), 'Expected a nonzero true response.')
    else:
        require(not np.any(delta) and not np.any(actual), 'Failed the zero command control.')
        gain = np.full(len(y), np.nan)
    response = ((delta-actual)**2).sum(1)/((y**2).sum((1, 2, 3))/2)
    if strength:
        oracle = np.column_stack([lengths, cosine, response, matched, optimal])
    return oracle, np.column_stack([selected, *motion(y, direction), *motion(p, direction),
                            *motion(np.maximum(0, p), direction), gain, response])


@torch.no_grad()
def verify(six, twelve, output):
    original, scale = {}, {}
    saved_products = products(output)
    if ('steps/scale', '') in saved_products:
        with (saved_products['steps/scale', '']/'scale.csv').open(newline='') as stream:
            for row in csv.DictReader(stream):
                key = row['cohort'], row['arm'], int(row['seed']), float(row['strength']), int(row['family'])
                require(key not in scale, 'Repeated length observation.')
                scale[key] = [float(row[k]) for k in ('length', 'cosine', 'original', 'matched')]
        require(bool(scale), 'Missing length observations.')
    path = saved_products['steps/strength', '']/'strength.csv'
    with path.open(newline='') as stream:
        for row in csv.DictReader(stream):
            key = row['cohort'], row['arm'], int(row['seed']), float(row['strength']), int(row['family'])
            require(key not in original, 'Repeated observation.')
            values = [float(row[k]) if row[k] else None for k in COLUMNS]
            require(all(x is None or np.isfinite(x) for x in values), 'Nonfinite field.')
            original[key] = values
    cases = list(scenes())
    arrays, contrasts = {}, {}
    for cohort, root, dataset, split, start in [('six', six, 'panel', 'train', 4_000_000),
                                               ('twelve', twelve, 'plumes', 'validation', 7_000_000)]:
        runs = products(root)
        ids = range(start, start+32)
        calibration = panel(runs['datasets/'+dataset, ''], split, ids, 'ordinary')
        for arm in ('direct', 'jepa'):
            rows, matched = [], []
            for seed in COHORTS[cohort]:
                state = load_file(runs[f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                np.testing.assert_array_equal(state['calibration'].numpy(), ids)
                model = JEPA(16).eval()
                model.load_state_dict({k: state[k] for k in model.state_dict()})
                w = readout(model, calibration)
                close(w[:-1], state['density'].numpy())
                close(w[-1], state['density_bias'].item())
                checked = []
                for strength, scene in zip(STRENGTHS, cases, strict=True):
                    oracle, expected = scores(model, w, scene, strength)
                    if strength and ('steps/scale', '') in saved_products:
                        values = np.array([scale.pop((cohort, arm, seed, strength, i)) for i in FAMILIES])
                        np.testing.assert_allclose(values, oracle[:, :4], atol=1e-8, rtol=1e-8, equal_nan=False)
                        matched.append(oracle.mean(axis=0))
                    saved = np.array([original.pop((cohort, arm, seed, strength, i)) for i in FAMILIES], dtype=float)
                    np.testing.assert_allclose(saved, expected, atol=1e-8, rtol=1e-8, equal_nan=True)
                    checked.append(saved)
                rows.append(checked)
            arrays[cohort, arm] = np.array(rows)
            if matched:
                contrasts[cohort, arm] = np.array(matched).reshape(len(COHORTS[cohort]), 4, 5)
    require(not original and not scale, 'Unexpected observation.')
    return arrays, contrasts


def contrast(name, values):
    n = len(values)
    half = {6: 2.5705818356363155, 12: 2.20098516009164}[n]*values.std(ddof=1)/np.sqrt(n)
    center = values.mean()
    print(f'{name:24s} {center: .5f} [{center-half: .5f}, {center+half: .5f}] positive {sum(values>0)}')
    return center > half


def summarize(arrays, writer):
    mask = arrays['six', 'direct'][0, 0, :, 0].astype(bool)
    print('selected', mask.sum(), 'of', len(mask))
    writer.writerow('cohort seed arm panel strength truth transverse predicted lateral clipped clipped_lateral gain response'.split())
    decisions = {}
    for cohort, seeds in COHORTS.items():
        data = {arm: dict(zip(COLUMNS, arrays[cohort, arm].transpose(3, 0, 1, 2), strict=True))
                for arm in ('direct', 'jepa')}
        for subset, select in [('selected', mask), ('all', np.ones_like(mask))]:
            print(cohort, subset)
            scores = {}
            for arm, fields in data.items():
                means = {name: values[:, :, select].mean(-1) for name, values in fields.items()}
                scores[arm] = means
                print(arm, 'minimum concentrations', *(round(fields[name][:, :, select].min(), 6)
                                                       for name in ('concentration', 'minimum', 'clipped_min')))
                for key in ('truth', 'transverse', 'predicted', 'lateral', 'clipped', 'gain', 'response'):
                    print(arm, key, np.round(means[key].mean(0), 5))
                for i, seed in enumerate(seeds):
                    for j, strength in enumerate(STRENGTHS):
                        row = [means[k][i, j] for k in ('truth', 'transverse', 'predicted', 'lateral',
                                                        'clipped', 'clipped_lateral', 'gain', 'response')]
                        writer.writerow([cohort, seed, arm, subset, strength, *(v if np.isfinite(v) else '' for v in row)])
            for field in ('predicted', 'clipped'):
                outcomes = []
                for name, weights in [('slope', STRENGTHS/(STRENGTHS@STRENGTHS)), ('full', np.eye(5)[-1])]:
                    print(field, name)
                    deficits = {a: (v['truth']-v[field])@weights for a, v in scores.items()}
                    for arm, values in deficits.items():
                        passed = contrast(arm+' lag', values)
                        if arm == 'jepa':
                            outcomes.append(passed)
                    outcomes.append(contrast('extra JEPA lag', deficits['jepa']-deficits['direct']))
                decisions[cohort, subset, field] = all(outcomes) and select.sum() >= 64
    for subset in ('selected', 'all'):
        for field in ('predicted', 'clipped'):
            print(subset, field, 'passes', all(decisions[c, subset, field] for c in COHORTS))


def length_report(contrasts, arrays, destination):
    records = []
    for cohort in COHORTS:
        print('Length control', cohort)
        direct, jepa = (contrasts[cohort, arm] for arm in ('direct', 'jepa'))
        for arm, data in [('direct', direct), ('jepa', jepa)]:
            for strength, row in zip(STRENGTHS[1:], data.mean(axis=0), strict=True):
                print(arm, strength, np.round(row, 6))
            contrast(arm+' reduction', data[:, -1, 2]-data[:, -1, 3])
            direct_rows = arrays[cohort, arm]
            selected = direct_rows[0, 0, :, 0].astype(bool)
            for seed, scores, metrics in zip(COHORTS[cohort], direct_rows, data[:, -1], strict=True):
                lag = (scores[:, selected, 1]-scores[:, selected, 4]).mean(1)
                slope = lag@STRENGTHS/(STRENGTHS@STRENGTHS)
                records.append([cohort, seed, arm, slope, lag[-1], scores[-1, :, 10].mean(), *metrics])
        length, cosine, original, matched, optimal = (direct[:, -1]-jepa[:, -1]).T
        contrast('direct length advantage', length)
        contrast('direct cosine advantage', cosine)
        contrast('JEPA original excess', -original)
        contrast('JEPA remaining excess', -matched)
        contrast('reduction in excess', matched-original)
        contrast('optimal excess', -optimal)
        contrast('removed by optimum', optimal-original)
    if destination:
        with destination.open('x', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow('cohort seed arm slope_deficit full_lag gain length cosine original matched optimal'.split())
            writer.writerows(records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('six', 'twelve', 'output', 'means'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--diagnostics', type=Path, help='also write full-strength fit means for the scale follow-up')
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    arrays, contrasts = verify(args.six, args.twelve, args.output)
    if args.diagnostics and not contrasts:
        raise ValueError('A scale export is required for the length diagnostic.')
    with args.means.open('x', newline='') as out:
        summarize(arrays, csv.writer(out, lineterminator='\n'))
    if contrasts:
        length_report(contrasts, arrays, args.diagnostics)
