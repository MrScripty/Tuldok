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


def statistics(rows, alignment):
    for domain in ('sharp', 'ordinary'):
        for mode in ('raw', 'joint'):
            print(domain, mode)
            groups = {}
            for arm in ('direct', 'jepa'):
                groups[arm] = np.stack([rows[arm, seed, domain, mode] for seed in FULL])
                print(arm, groups[arm].mean(axis=0))
            delta = groups['jepa']-groups['direct']
            if alignment:
                tests = [('before', delta[:, 1]), ('after', delta[:, 3]), ('half', delta[:, 1]-2*delta[:, 3])]
            else:
                tests = [('centered', delta[:, 1]+delta[:, 2]), ('phase-amplitude', delta[:, 2]-delta[:, 1])]
            for label, d in tests:
                half = 2.20098516009164*stdev(d)/len(FULL)**.5
                print(label, mean(d), mean(d)-half, mean(d)+half, 'positive', int(sum(d > 0)))


@torch.no_grad()
def check(source, output, alignment, fields):
    subject, score, start = (('alignment', displacement, 73_000_000) if alignment else
                             ('phase', transform, 72_000_000))
    original = products(source)
    calibration = panel(original['datasets/plumes', ''], 'validation', range(52_000_000, 52_000_032), 'ordinary')
    ids = range(start, start+64)
    cases = {}
    for domain, width in [('ordinary', 1.), ('sharp', .5)]:
        frames, commands = simulate(ids, width)
        cases[domain] = (torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24)),
                         torch.from_numpy(commands[:, :, 8:16].reshape(-1, 8, 24, 24, 2)),
                         frames[:, :, 16].reshape(-1, 24, 24).astype('f8'))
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
            for domain, (_, _, truth) in cases.items():
                for mode in ('joint', 'raw'):
                    prefix = arm, seed, domain, mode
                    observed = np.array([rows.pop((*prefix, i, j)) for i in ids for j in (0, 1)])
                    expected = score(result[domain][mode], truth)
                    np.testing.assert_allclose(observed, expected, atol=1e-9, rtol=1e-9, equal_nan=False)
                    means[prefix] = observed.mean(axis=0)
    require(not rows, 'Extra observations.')
    return means


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('means', type=Path)
    parser.add_argument('--alignment', action='store_true')
    args = parser.parse_args()
    fields = (['excluded', 'before', 'integer', 'quarter', 'dy', 'dx'] if args.alignment else
              ['offset', 'amplitude', 'phase', 'total'])
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    means = check(args.source, args.output, args.alignment, fields)
    with args.means.open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['model', 'seed', 'domain', 'mode', *fields])
        for key, values in means.items():
            writer.writerow([*key, *values])
    statistics(means, args.alignment)
