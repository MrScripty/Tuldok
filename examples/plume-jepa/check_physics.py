"""Audit physical bias separately from global relative error on the frozen W33 outputs."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np

from verify import products, read
from verify_readouts import close


def measure(predicted, target):
    axes = (1, 2)
    truth = target.sum(axes)
    bias = (predicted.sum(axes)-truth)/truth
    error = predicted-target
    uniform = error.mean(axes, keepdims=True)
    denominator = (target**2).sum(axes)
    uniform_energy = uniform.ravel()**2*predicted[0].size/denominator
    centered_energy = ((error-uniform)**2).sum(axes)/denominator
    total = (error**2).sum(axes)/denominator
    close(total, uniform_energy+centered_energy)
    return (bias.mean(), np.abs(bias).mean(), (predicted < 0).mean(), uniform_energy.mean(),
            centered_energy.mean(), total.mean())


def rows(folder):
    runs = products(folder)
    with np.load(runs['datasets/plumes', '']/'test.npz') as data:
        ids = data['ids']
        cases = {d: data[d].reshape(-1, 2, 24, 24).astype('f8') for d in ('ordinary', 'sharp', 'sink')}
    for (ref, name), out in sorted(runs.items()):
        if ref != 'benchmarks/test':
            continue
        values = read(out/'results.json')['values']
        with np.load(out/'fields.npz') as saved:
            np.testing.assert_array_equal(saved['ids'], ids)
            for domain, pair in cases.items():
                predicted = saved[domain]
                if name.startswith(('joint-', 'mass-')):
                    close(predicted.sum((1, 2)), pair[:, 0].sum((1, 2)))
                if name.startswith(('joint-', 'positive-')) and predicted.min() < 0:
                    raise ValueError('Expected nonnegative densities.')
                result = measure(predicted, pair[:, 1])
                close(result[-1], np.mean([v['value']**2 for v in values if v['metric'] == domain+'_density']))
                yield [name, domain, *result]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['subject', 'domain', 'signed_mass', 'absolute_mass', 'negative_fraction',
                     'uniform_energy', 'centered_energy', 'total_energy'])
    writer.writerows(rows(parser.parse_args().outputs))
