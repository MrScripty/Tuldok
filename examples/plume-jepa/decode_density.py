"""Read density before and after normalization without updating the saved plume networks."""
import argparse
import json
from pathlib import Path
import statistics

import numpy as np
from safetensors.torch import load_file
import torch

from verify import JEPA, products, read, require
from jepa import normalize
from simulate import check, simulate
from spatial_access import COHORTS
from tuldok_project.uncertainty import paired_t_margin
from verify_readouts import gradient

SEEDS = {**COHORTS, 'constraints': (1601, 1607, 1609, 1613, 1619, 1621, 1627, 1637, 1657, 1663, 1667, 1669)}
ARMS = ('direct', 'jepa')


def panels():
    """Return calibration and held-out observations with each family's two futures adjacent."""
    outputs, hashes = {}, {}
    for name, start, n, scale in [('calibration', 57, 32, 1.), ('ordinary', 58, 64, 1.), ('sharp', 58, 64, .5)]:
        ids = np.arange(n) + start*10**6
        frames, commands = simulate(ids, scale)
        seen = {}
        check(ids, frames, commands, seen)
        require(set(hashes).isdisjoint(seen.values()), 'Repeated initial condition.')
        hashes.update(dict.fromkeys(seen.values()))
        observed = torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24).copy())
        actions = torch.from_numpy(commands[:, :, 8:16].reshape(-1, 8, 24, 24, 2).copy())
        outputs[name] = observed, actions, frames[:, :, 16].reshape(-1, 24, 24).astype('f8')
    require(torch.equal(outputs['ordinary'][1], outputs['sharp'][1]), 'Different test actions.')
    return outputs


def activations(model, observed, commands):
    code = normalize(model.context(observed[:, None]))
    control = commands.movedim(-1, 2).flatten(1, 2)*4
    residual = code + model.predictor(torch.cat([code, control], dim=1))
    final = normalize(residual)
    require(torch.equal(final, model(observed, commands, True)), 'Forward pass changed.')
    return {name: x.movedim(1, -1).reshape(-1, 16).double().numpy()
            for name, x in [('before', residual), ('after', final)]}


def expand(x):
    # Each cross term occurs once. Never mix locations or families.
    i, j = np.triu_indices(x.shape[1])
    out = np.empty((len(x), x.shape[1]+len(i)), dtype=x.dtype, order='F')
    out[:, :x.shape[1]] = x
    for col, (left, right) in enumerate(zip(i, j, strict=True), x.shape[1]):
        out[:, col] = x[:, left]*x[:, right]
    return out


def ridge(x, target, alternate=False):
    if alternate:
        a = np.ones((len(x)+x.shape[1], x.shape[1]+1))
        a[:len(x), :-1] = x
        a[len(x):] = .1*np.eye(x.shape[1], x.shape[1]+1)
        b = np.pad(target.ravel(), (0, x.shape[1]))
        return np.linalg.lstsq(a, b, rcond=None)[0]
    center = x.mean(axis=0)
    design = x-center
    y = target.ravel()
    w = np.linalg.solve(design.T@design + .01*np.eye(x.shape[1]), design.T@(y-y.mean()))
    return np.r_[w, y.mean()-center@w]


def measure(prediction, truth):
    def error(x, y):
        e = np.linalg.norm(x-y, axis=(1, 2))/np.linalg.norm(y, axis=(1, 2))
        require(np.isfinite(e).all(), 'Undefined error.')
        return e.reshape(-1, 2)
    reversed_pair = truth.reshape(-1, 2, 24, 24)[:, ::-1].reshape(truth.shape)
    return dict(density=error(prediction, truth), front=error(gradient(prediction), gradient(truth)),
                swapped=error(prediction, reversed_pair))


def probe(model, data, alternate):
    states = {domain: activations(model, x, u) for domain, (x, u, _) in data.items()}
    for layer in ('before', 'after'):
        for name, design in [('affine', np.asarray), ('quadratic', expand)]:
            params = ridge(design(states['calibration'][layer]), data['calibration'][2], alternate)
            values = {}
            for domain in ('ordinary', 'sharp'):
                truth = data[domain][2]
                pred = (design(states[domain][layer])@params[:-1]+params[-1]).reshape(truth.shape)
                for key, scores in measure(pred, truth).items():
                    values[domain+'/'+key] = scores
            yield layer+'/'+name, params, values


def contrast(values, seeds, domain='sharp', layer='after'):
    def gap(seed, method):
        direct, jepa = [values[f'{arm}-s{seed}/{layer}/{method}/{domain}/density'].mean() for arm in ARMS]
        return float(jepa-direct)
    changes = [gap(s, 'quadratic')-gap(s, 'affine') for s in seeds]
    mean = statistics.mean(changes)
    half = paired_t_margin(statistics.stdev(changes)/len(seeds)**.5, len(seeds))
    return dict(changes=changes, mean=mean, low=mean-half, high=mean+half)


@torch.no_grad()
def analyse(root, cohort, output, alternate=False):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(root)
    data = panels()
    scores, params, origins = {}, {}, {}
    seeds = SEEDS[cohort]
    filename = 'probes.safetensors' if cohort == 'constraints' else 'probe.safetensors'
    for seed in seeds:
        starts = set()
        for arm in ARMS:
            subject = f'{arm}-s{seed}'
            directory = runs['recipes/'+subject, '']
            fit = read(directory/'fit.json')
            require(fit['config']['seed'] == seed and fit['config']['objective'] == arm
                    and fit['steps'] == (698 if arm == 'direct' else 687), 'Unexpected fit.')
            starts.add((fit['initial_sha256'], fit['prefix_sha256']))
            state = load_file(directory/filename)
            model = JEPA(16).eval().requires_grad_(False)
            model.load_state_dict({k: state[k] for k in model.state_dict()})
            origins[subject] = directory.name
            for name, w, evaluations in probe(model, data, alternate):
                prefix = subject+'/'+name
                params[prefix] = w
                scores.update({prefix+'/'+k: v for k, v in evaluations.items()})
        require(len(starts) == 1, 'Training pair mismatch.')
    report = dict(cohort=cohort, seeds=seeds, source_runs=origins, alternate=alternate,
                  sharp_after=contrast(scores, seeds))
    output.mkdir()
    np.savez(output/'weights.npz', **params)
    np.savez(output/'scores.npz', **scores)
    (output/'report.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', choices=SEEDS)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--alternate', action='store_true')
    args = parser.parse_args()
    analyse(args.outputs, args.cohort, args.destination, args.alternate)
