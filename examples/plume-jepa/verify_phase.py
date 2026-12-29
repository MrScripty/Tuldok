"""Check frozen forecasts independently and emit equal-weight seed means."""
import argparse
import csv
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from verify_constraints import FULL, forecasts, panel, products, require, simulate


def transform(p, y):
    # Dense DFT in place of FFT. Phase cost is the remaining centered energy.
    x = np.arange(24)
    basis = np.exp(-2j*np.pi*np.outer(x, x)/24)/np.sqrt(24)
    axes = (1, 2)
    energy = (y*y).sum(axis=axes)
    residual = p-y
    shift = residual.mean(axis=axes, keepdims=True)
    centered = ((residual-shift)**2).sum(axis=axes)
    amplitude = (abs(basis @ p @ basis)-abs(basis @ y @ basis))**2
    amplitude[:, 0, 0] = 0
    power = amplitude.sum(axis=axes)
    return np.column_stack([shift.ravel()**2*576, power, centered-power,
                            (residual**2).sum(axis=axes)])/energy[:, None]


def displacement(p, y):
    # Evaluate the inner product at all displacements directly using trigonometric matrices.
    x = np.arange(24)
    basis = np.exp(-2j*np.pi*np.outer(x, x)/24)/np.sqrt(24)
    a, b = basis @ p @ basis, basis @ y @ basis
    a[:, 0, 0] = b[:, 0, 0] = 0
    axes = (-2, -1)
    centered = (abs(a-b)**2).sum(axis=axes)
    keep = np.arange(24) != 12
    a, b = [z[:, keep][:, :, keep] for z in (a, b)]
    frequencies = np.r_[0:12, -11:0]
    steps = np.arange(-48, 48)/4
    ramp = np.exp(-2j*np.pi*np.outer(steps, frequencies)/24)
    distance = (abs(a)**2+abs(b)**2).sum(axis=axes)[:, None, None] - 2*(ramp @ (a*b.conj()) @ ramp.T).real
    best = distance.min(axis=axes)
    integer = distance[:, ::4, ::4].min(axis=axes)
    before = distance[:, 48, 48]
    ids = np.unravel_index(distance.reshape(len(y), -1).argmin(axis=1), (96, 96))
    errors = np.column_stack([centered-before, before, integer, best])/(y*y).sum(axis=axes)[:, None]
    return np.column_stack([errors, steps[ids[0]], steps[ids[1]]])


def correlation(p, y):
    # Independent of the direct phase ramps in fixed_shift. Zero-pad in frequency.
    a, b = (np.fft.fft2(v, norm='ortho') for v in (p, y))
    cross = a.conj()*b
    cross[:, 0, 0] = cross[:, 12, :] = cross[:, :, 12] = 0
    padded = np.zeros((len(y), 96, 96), complex)
    k = np.r_[0:12, -12:0]
    padded[:, k[:, None], k] = cross/(y*y).sum((1, 2), keepdims=True)
    return np.fft.ifft2(padded, norm='forward').real


def transferred(train, target, p, y):
    i, j = divmod(int(correlation(train, target).mean(axis=0).argmax()), 96)
    c = correlation(p, y)
    delta = np.fft.fft2(p-y, norm='ortho')
    delta[:, 0, 0] = delta[:, 12, :] = delta[:, :, 12] = 0
    before = (abs(delta)**2).sum((1, 2))/(y*y).sum((1, 2))
    scores = before[:, None, None]+2*(c[:, 0, 0, None, None]-c)
    offsets = np.broadcast_to([((v+48)%96-48)/4 for v in (i, j)], (len(y), 2))
    return np.column_stack([offsets, before, scores[:, i, j], scores.min(axis=(1, 2))])


def statistics(rows, subject):
    for domain in ('sharp', 'ordinary'):
        for mode in ('raw', 'joint'):
            print(domain, mode)
            groups = {}
            for arm in ('direct', 'jepa'):
                groups[arm] = np.stack([rows[arm, seed, domain, mode] for seed in FULL])
                print(arm, groups[arm].mean(axis=0))
            delta = groups['jepa']-groups['direct']
            if subject == 'fixed':
                before, fixed, oracle = delta[:, 2:].T
                tests = [('before', before), ('oracle benefit', before-oracle), ('fixed benefit', before-fixed),
                         ('half', 2*(before-fixed)-(before-oracle))]
            elif subject == 'alignment':
                tests = [('before', delta[:, 1]), ('after', delta[:, 3]), ('half', delta[:, 1]-2*delta[:, 3])]
            else:
                tests = [('centered', delta[:, 1]+delta[:, 2]), ('phase-amplitude', delta[:, 2]-delta[:, 1])]
            for label, d in tests:
                half = 2.20098516009164*stdev(d)/len(FULL)**.5
                print(label, mean(d), mean(d)-half, mean(d)+half, 'positive', int(sum(d > 0)))


def scenes(ids):
    cases = {}
    for domain, width in [('ordinary', 1.), ('sharp', .5)]:
        frames, commands = simulate(ids, width)
        cases[domain] = (torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24)),
                         torch.from_numpy(commands[:, :, 8:16].reshape(-1, 8, 24, 24, 2)),
                         frames[:, :, 16].reshape(-1, 24, 24).astype('f8'))
    return cases


@torch.no_grad()
def check(source, output, subject, fields):
    start = {'phase': 72_000_000, 'alignment': 73_000_000, 'fixed': 75_000_000}[subject]
    original = products(source)
    calibration = panel(original['datasets/plumes', ''], 'validation', range(52_000_000, 52_000_032), 'ordinary')
    ids = range(start, start+64)
    cases = scenes(ids)
    if subject == 'fixed':
        extra = scenes(range(74_000_000, 74_000_064))
    rows, means = {}, {}
    with (products(output)['steps/'+subject, '']/(subject+'.csv')).open(newline='') as stream:
        for row in csv.DictReader(stream):
            key = (row['model'], int(row['seed']), row['domain'], row['mode'], int(row['family']), int(row['future']))
            require(key not in rows, 'Duplicate observation.')
            rows[key] = [float(row[k]) for k in fields]
    for seed in FULL:
        for arm in ('direct', 'jepa'):
            state = load_file(original[f'recipes/{arm}-s{seed}', '']/'probes.safetensors')
            result = forecasts(state, calibration, cases)
            if subject == 'fixed':
                fitted = forecasts(state, calibration, extra)
            for domain, (_, _, truth) in cases.items():
                for mode in ('joint', 'raw'):
                    prefix = arm, seed, domain, mode
                    observed = np.array([rows.pop((*prefix, i, j)) for i in ids for j in (0, 1)])
                    p = result[domain][mode]
                    if subject == 'fixed':
                        expected = transferred(fitted[domain][mode], extra[domain][2], p, truth)
                    elif subject == 'alignment':
                        expected = displacement(p, truth)
                    else:
                        expected = transform(p, truth)
                    np.testing.assert_allclose(observed, expected, atol=1e-9, rtol=1e-9, equal_nan=False)
                    means[prefix] = observed.mean(axis=0)
    require(not rows, 'Extra observations.')
    return means


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('means', type=Path)
    control = parser.add_mutually_exclusive_group()
    control.add_argument('--alignment', dest='subject', action='store_const', const='alignment')
    control.add_argument('--fixed', dest='subject', action='store_const', const='fixed')
    parser.set_defaults(subject='phase')
    args = parser.parse_args()
    fields = {'phase': ['offset', 'amplitude', 'phase', 'total'],
              'alignment': ['excluded', 'before', 'integer', 'quarter', 'dy', 'dx'],
              'fixed': ['dy', 'dx', 'before', 'fixed', 'oracle']}[args.subject]
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    means = check(args.source, args.output, args.subject, fields)
    with args.means.open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['model', 'seed', 'domain', 'mode', *fields])
        for key, values in means.items():
            writer.writerow([*key, *values])
    statistics(means, args.subject)
