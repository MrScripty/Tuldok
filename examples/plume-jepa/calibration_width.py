"""W27. Refit readouts on paired half-width calibration scenes with all predictors frozen."""
import argparse
import json
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project.uncertainty import paired_t_margin
from verify import JEPA, products, require
from verify_readouts import gradient as numpy_gradient
from prepare_readouts import SEEDS
from fit_readouts import fields, gradient, readout
from simulate import check, simulate

WIDTHS = ('ordinary', 'sharp')
ARMS = ('direct', 'jepa')
METHODS = ('magnitude', 'density', 'density_itself')


def prepare(calibration, panel, start):
    ids = np.arange(start, start+32)
    test_ids = np.arange(start+1_000_000, start+1_000_064)
    np.testing.assert_array_equal(calibration['ids'], ids)
    np.testing.assert_array_equal(panel['ids'], test_ids)
    hashes = set()
    for dataset in (calibration, panel):
        for domain, width in zip(WIDTHS, (1., 0.5), strict=True):
            frames, actions = simulate(dataset['ids'], width)
            seen = {}
            check(dataset['ids'], frames, actions, seen)
            require(hashes.isdisjoint(seen.values()), 'Repeated initial state.')
            hashes.update(seen.values())
            np.testing.assert_array_equal(actions[:, :, 8:16], dataset['actions'])
            inputs = frames[:, :, [8, 16]]
            if dataset is calibration and domain == 'sharp':
                calibration[domain] = inputs
            else:
                np.testing.assert_array_equal(inputs, dataset[domain])


def verify_probe(training, target, inputs, truth, expected):
    """Check the ridge solve, finite differences and relative errors independently of PyTorch."""
    x = training.movedim(1, -1).numpy().reshape(-1, 16).astype('f8')
    y = target.numpy()
    design = np.vstack((np.column_stack((x, np.ones(len(x)))), 0.1*np.eye(16, 17)))
    for method in METHODS:
        label = numpy_gradient(y) if method == 'magnitude' else y
        beta = np.linalg.lstsq(design, np.r_[label.ravel(), np.zeros(16)], rcond=None)[0]
        pred = inputs.movedim(1, -1).numpy().astype('f8') @ beta[:-1] + beta[-1]
        if method == 'density':
            pred = numpy_gradient(pred)
        ref = truth.numpy() if method == 'density_itself' else numpy_gradient(truth.numpy())
        scores = np.sqrt(np.sum((pred-ref)**2, axis=(1, 2)) / np.sum(ref**2, axis=(1, 2)))
        np.testing.assert_allclose(scores.reshape(-1, 2), expected[method], rtol=1e-8, atol=1e-8, equal_nan=False)


def evaluate(state, saved, calibration, panel):
    model = JEPA(16).eval()
    model.load_state_dict({k: state[k] for k in model.state_dict()})
    np.testing.assert_array_equal(state['calibration'].numpy(), calibration['ids'])
    np.testing.assert_array_equal(saved['ids'], panel['ids'])
    tests = {w: fields(model, panel, w) for w in WIDTHS}
    for source in WIDTHS:
        training, target = fields(model, calibration, source)
        probes = {k: readout(training, t) for k, t in [('density', target), ('magnitude', gradient(target))]}
        for domain, (inputs, truth) in tests.items():
            x = inputs.movedim(1, -1).double()
            rho = x @ probes['density'][0] + probes['density'][1]
            scalar = x @ probes['magnitude'][0] + probes['magnitude'][1]
            predictions = dict(magnitude=scalar, density=gradient(rho), density_itself=rho)
            front = gradient(truth)
            if source == 'ordinary':
                for key, tensor in [('truth', front), ('density', predictions['density']), ('magnitude', scalar)]:
                    np.testing.assert_allclose(tensor.numpy(), saved[domain+'_'+key], rtol=1e-8, atol=1e-8, equal_nan=False)
            scores = {}
            for key, pred in predictions.items():
                ref = truth if key == 'density_itself' else front
                scores[key] = ((pred-ref).norm(dim=(1, 2))/ref.norm(dim=(1, 2))).numpy().reshape(-1, 2)
            verify_probe(training, target, inputs, truth, scores)
            for key, errors in scores.items():
                yield source, domain, key, errors


def summarize(cases, seeds):
    result, effects = {}, []
    for domain in WIDTHS:
        for source in WIDTHS:
            row = {}
            for method in METHODS:
                arms = {arm: [float(cases[f'{source}/{domain}/{method}/{arm}-s{s}'].mean(1).mean()) for s in seeds]
                        for arm in ARMS}
                gaps = [j-d for j, d in zip(arms['jepa'], arms['direct'], strict=True)]
                row[method] = dict(direct=mean(arms['direct']), jepa=mean(arms['jepa']), gap=mean(gaps), gaps=gaps)
            result[source+'/'+domain] = row
    for index in range(len(seeds)):
        delta = [result[source+'/sharp']['density']['gaps'][index] -
                 result[source+'/sharp']['magnitude']['gaps'][index] for source in WIDTHS]
        effects.append(delta[1]-delta[0])
    margin = paired_t_margin(stdev(effects)/len(seeds)**0.5, len(seeds))
    return dict(seeds=seeds, means=result, effects=effects, estimate=mean(effects),
                interval=[mean(effects)-margin, mean(effects)+margin])


@torch.no_grad()
def analyse(folder, six, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(folder)
    seeds = (71, 83, 97, 109, 127, 139) if six else SEEDS
    data = runs['datasets/panel' if six else 'datasets/plumes', '']
    cases = {}
    with np.load(data/('train.npz' if six else 'validation.npz')) as source, np.load(data/'test.npz') as panel:
        calibration = dict(source)
        prepare(calibration, panel, 4_000_000 if six else 7_000_000)
        for seed in seeds:
            for arm in ARMS:
                name = f'{arm}-s{seed}'
                weights = load_file(runs['recipes/'+name, '']/'probe.safetensors')
                evaluation, = [p for (ref, s), p in runs.items() if ref.startswith('benchmarks/') and s == name]
                with np.load(evaluation/'fields.npz') as saved:
                    for source_width, domain, key, scores in evaluate(weights, saved, calibration, panel):
                        cases[f'{source_width}/{domain}/{key}/{name}'] = scores
        with output.open('xb') as stream:
            np.savez_compressed(stream, ids=panel['ids'], **cases)
    return summarize(cases, seeds)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', choices=('six', 'twelve'))
    parser.add_argument('products', type=Path)
    parser.add_argument('scores', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyse(args.products, args.cohort == 'six', args.scores), allow_nan=False, indent=2))
