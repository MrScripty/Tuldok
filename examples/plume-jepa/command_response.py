"""Reconstruct the density predictions and attribute error to the shared and differing futures."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from decode_density import ARMS, JEPA, SEEDS, panels, products, read, require


def response(predicted, actual):
    """Group adjacent futures. Shared energy plus response energy equals total relative squared error."""
    if predicted.shape != actual.shape or predicted.ndim != 3 or len(actual) % 2:
        raise ValueError('Expected paired grids.')
    y, p = (field.reshape(len(field)//2, 2, -1) for field in (actual, predicted))
    delta, estimate = ((x[:, 0]-x[:, 1])/2 for x in (y, p))
    scale = (y**2).sum(2).mean(1)
    energy = (delta**2).sum(1)
    require((energy > 0).all(), 'The true futures must differ.')
    shared = ((p-y).mean(1)**2).sum(1)/scale
    different = ((estimate-delta)**2).sum(1)/scale
    gain = (estimate*delta).sum(1)/energy
    total = ((p-y)**2).sum((1, 2))/(y**2).sum((1, 2))
    require(np.isfinite(total).all() and np.isfinite(gain).all(), 'Expected finite results.')
    np.testing.assert_allclose(shared+different, total, atol=1e-12, rtol=1e-12)
    return shared, different, gain


def predict(x, weights):
    """Evaluate the polynomial as a quadratic form instead of expanding the inputs."""
    width = x.shape[-1]
    y = x@weights[:width]+weights[-1]
    if len(weights) > width+1:
        matrix = np.zeros((width, width))
        matrix[np.triu_indices(width)] = weights[width:-1]
        y += ((x@matrix)*x).sum(-1)
    return y


def networks(directory, decoded):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(directory)
    report = read(decoded/'report.json')
    cohort = report['cohort']
    filename = 'probes.safetensors' if cohort == 'constraints' else 'probe.safetensors'
    for seed in SEEDS[cohort]:
        for arm in ARMS:
            subject = f'{arm}-s{seed}'
            fit = runs['recipes/'+subject, '']
            require(fit.name == report['source_runs'][subject], 'Different source run.')
            model = JEPA(16).eval()
            state = load_file(fit/filename)
            model.load_state_dict({k: state[k] for k in model.state_dict()})
            yield cohort, seed, arm, model


@torch.no_grad()
def rows(directory, decoded):
    observed, actions, truth = panels()['sharp']
    with np.load(decoded/'weights.npz') as weights, np.load(decoded/'scores.npz') as scores:
        for cohort, seed, arm, model in networks(directory, decoded):
            subject = f'{arm}-s{seed}'
            x = model(observed, actions, True).movedim(1, -1).double().numpy()
            for method in ('affine', 'quadratic'):
                key = f'{subject}/after/{method}'
                prediction = predict(x, weights[key])
                errors = np.sqrt(((prediction-truth)**2).sum((1, 2))/(truth**2).sum((1, 2)))
                np.testing.assert_allclose(errors, scores[key+'/sharp/density'].ravel(), atol=1e-9, rtol=1e-9)
                for i, row in enumerate(zip(*response(prediction, truth), strict=True)):
                    yield [cohort, seed, arm, method, 58_000_000+i, *row]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('decoded', type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['cohort', 'seed', 'arm', 'method', 'family', 'shared', 'response', 'gain'])
    writer.writerows(rows(args.outputs, args.decoded))
