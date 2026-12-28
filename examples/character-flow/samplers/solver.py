"""Measure conditional generation on fixed EMA weights with a fixed budget of velocity calls."""
from datetime import date
import json
from pathlib import Path
import resource
import statistics
import sys
import time

import numpy as np
import torch

from evaluate import COUNT, distance, grid, load, panel, pixels, pool
from flow import PIXELS, integrate

CALLS = {'euler32': 32, 'euler8': 8, 'midpoint4': 8}
PANELS = {'validation': (419, 0), 'test': (2821, 64)}


@torch.inference_mode()
def solve(method, model, noise, labels):
    """Keep the same five time points for all three methods."""
    if method != 'midpoint4':
        return integrate(model, noise, labels, steps=CALLS[method])
    x = noise
    states = [x]
    for i in range(4):
        t = x.new_full((len(x),), i / 4)
        middle = x + model(x, t, labels) / 8
        x = x + model(middle, t + 1/8, labels) / 4
        states.append(x)
    result = torch.stack(states)
    if not torch.isfinite(result).all():
        raise ValueError('Non-finite midpoint trajectory.')
    return result


def references(data, split):
    seed, start = PANELS[split]
    real, labels, ids = panel(data, start + COUNT)
    if len(np.unique(ids)) != len(ids):
        raise ValueError('Duplicate record ID in the reference panel.')
    keep = np.arange(len(ids)).reshape(10, -1)[:, start:].flatten()
    noise = torch.randn(COUNT, PIXELS, generator=torch.Generator().manual_seed(seed)).repeat(10, 1)
    return real[keep], labels[keep], ids[keep], noise


@torch.inference_mode()
def evaluate(data, bank, split, weights, subject, benchmark, out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    method = subject.rsplit('-', 1)[-1]
    model = load(weights)
    real, labels, ids, noise = references(data, split)
    paths = solve(method, model, noise, labels)
    timings = []
    for _ in range(3):
        start = time.perf_counter()
        repeat = solve(method, model, noise, labels)
        timings.append(time.perf_counter() - start)
        if not torch.equal(paths, repeat):
            raise ValueError('Sampling changed on identical inputs.')
        del repeat

    samples = paths[-1]
    generated, reference = pool(pixels(samples)), pool(real)
    bank_x, bank_y, _ = panel(bank, 200)
    predicted = bank_y[torch.cdist(generated, pool(bank_x)).argmin(dim=1)]
    values = []
    for k in range(10):
        mask = labels == k
        energy, spread = distance(generated[mask], reference[mask])
        agreement = (predicted[mask] == k).double().mean().item()
        for key, value in [('energy', energy), ('spread', spread), ('agreement', agreement)]:
            values.append(dict(case=f'{split}-{k}', metric=key, value=value))
    out.mkdir(exist_ok=True)
    result = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='',
                  produced=date.today().isoformat(), values=values)
    (out / 'results.json').write_text(json.dumps(result, allow_nan=False))
    np.savez(out / 'observations.npz', labels=labels.numpy(), ids=ids, generated=samples.numpy(),
             predicted=predicted.numpy(), path=paths[:, ::COUNT].numpy())
    grid(samples.reshape(10, COUNT, PIXELS)[:, :8]).save(out / 'samples.png')
    grid(paths[:, ::COUNT]).save(out / 'trajectory.png')
    info = dict(method=method, calls=CALLS[method], seed=PANELS[split][0], samples=len(labels),
                seconds=timings, median_seconds=statistics.median(timings),
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (out / 'sampling.json').write_text(json.dumps(info, allow_nan=False))


if __name__ == '__main__':
    evaluate(*sys.argv[1:7], Path(sys.argv[7]))
