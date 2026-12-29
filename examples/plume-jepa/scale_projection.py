"""Compare two mass corrections on the frozen field predictions of W31."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np

from verify import products, require
from verify_readouts import close, gradient


def project(field, mass):
    """Find the unique least-squares field with nonnegative entries and the requested row sum."""
    if (not np.isfinite(field).all() or not np.isfinite(mass).all() or (mass <= 0).any()
            or field.ndim != 2 or mass.shape != (len(field), 1)):
        raise ValueError('Use finite flattened fields and one positive mass per row.')
    ordered = np.sort(field, axis=1)[:, ::-1]
    levels = (np.cumsum(ordered, axis=1)-mass)/np.arange(1, field.shape[1]+1)
    last = (ordered > levels).sum(1, keepdims=True)-1
    return np.maximum(field-np.take_along_axis(levels, last, axis=1), 0.)


def bisect(field, mass):
    low, high = field.min(1, keepdims=True)-mass, field.max(1, keepdims=True)
    for _ in range(64):
        midpoint = (low+high)/2
        larger = np.maximum(field-midpoint, 0.).sum(1, keepdims=True) > mass
        low, high = np.where(larger, midpoint, low), np.where(larger, high, midpoint)
    return np.maximum(field-high, 0.)


def corrections(field, observed):
    shape = field.shape
    raw = field.reshape(len(field), -1)
    mass = observed.reshape(raw.shape).sum(1, keepdims=True, dtype='f8')
    shifted = raw + (mass-raw.sum(1, keepdims=True))/raw.shape[1]
    constrained = project(raw, mass)
    close(constrained, bisect(raw, mass))
    for y in (shifted, constrained):
        close(y.sum(1, keepdims=True), mass)
    close(gradient(shifted.reshape(shape)), gradient(field))
    return dict(raw=field, mean=shifted.reshape(shape), simplex=constrained.reshape(shape))


def diagnostics(field, truth):
    def error(y, t):
        return (np.linalg.norm(y-t, axis=(1, 2))/np.linalg.norm(t, axis=(1, 2))).mean()

    centered = truth-truth.mean((1, 2), keepdims=True)
    gain = (field*centered).sum((1, 2))/(centered**2).sum((1, 2))
    return error(field, truth), error(gradient(field), gradient(truth)), gain.mean(), (field < 0).mean()


def rows(folder):
    runs = products(folder)
    with np.load(runs['datasets/plumes', '']/'test.npz') as panel:
        ids = panel['ids']
        panels = {d: panel[d].reshape(-1, 2, 24, 24).astype('f8') for d in ('sharp', 'ordinary')}
    for (key, name), out in sorted(runs.items()):
        if key != 'benchmarks/test' or not name.startswith(('raw-', 'both-')):
            continue
        with np.load(out/'fields.npz') as predictions:
            np.testing.assert_array_equal(ids, predictions['ids'])
            for domain, frames in panels.items():
                field = predictions[domain+'_field']
                close(gradient(field), predictions[domain+'_derived'])
                require(np.all(frames[:, 1] >= 0), 'Truth has negative density.')
                np.testing.assert_allclose(frames[:, 0].sum((1, 2)), frames[:, 1].sum((1, 2)), rtol=1e-6)
                for method, corrected in corrections(field, frames[:, 0]).items():
                    yield [name, domain, method, *diagnostics(corrected, frames[:, 1])]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['subject', 'domain', 'correction', 'field', 'front', 'gain', 'negative'])
    writer.writerows(rows(parser.parse_args().outputs))
