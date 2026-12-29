"""Verify a command training project offline and recover the primary contrast from individual families."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from safetensors.torch import load_file
import torch

from prepare_commands import ARMS, FULL, SHORT
from verify import error, products, read, require
from verify_readouts import JEPA, gradient, panel, simulate
from simulate import step


def close(x, y):
    np.testing.assert_allclose(x, y, rtol=1e-8, atol=1e-8, equal_nan=False)


def training(path, ids):
    with np.load(path/'train.npz') as data:
        np.testing.assert_array_equal(data['ids'], ids)
        frames, actions = simulate(ids)
        initial = data['frames']
        np.testing.assert_array_equal(initial, frames[:, :, 8:41])
        np.testing.assert_array_equal(data['actions'], actions[:, :, 8:])
        target = data['future']
        require(target.shape == (len(ids), 2, 33, 2, 24, 24), 'Wrong training layout.')
        # Each observed trajectory branches independently from its stored FP32 state.
        for source in range(2):
            for command in range(2):
                y = initial[:, source]
                for offset in range(8, 16):
                    y = step(y, actions[:, command, offset:offset+33])
                np.testing.assert_array_equal(y, target[:, source, :, command])


def design(model, example):
    x, u, y = example
    raw = model(x, u, True).movedim(1, -1).numpy().reshape(-1, 16).astype('f8')
    return np.column_stack((raw, np.ones(len(raw))))


def evaluate(out, name, model, state, cal, cases, test_ids, families):
    matrix = np.vstack((design(model, cal), .1*np.eye(16, 17)))
    weights = []
    for key, target in [('density', cal[2]), ('magnitude', gradient(cal[2]))]:
        w = np.linalg.lstsq(matrix, np.r_[target.ravel(), np.zeros(16)], rcond=None)[0]
        close(w[:-1], state[key].numpy())
        close(w[-1], state[key+'_bias'].item())
        weights.append(w)
    rows = read(out/'results.json')
    require(rows['subject'] == name and rows['benchmark'] == 'test', 'Evaluation label changed.')
    recorded = {(row['metric'], row['case']): row['value'] for row in rows['values']}
    expected, summary = {}, {}
    with np.load(out/'fields.npz') as fields:
        np.testing.assert_array_equal(fields['ids'], test_ids)
        for domain, case in cases.items():
            y = case[2]
            x = design(model, case)
            a, m = [(x@w).reshape(y.shape) for w in weights]
            close(a, fields[domain+'_density'])
            close(m, fields[domain+'_magnitude'])
            dy = y[::2]-y[1::2]
            da = a[::2]-a[1::2]
            total = (y**2).sum((1, 2)).reshape(-1, 2).sum(1)
            scores = dict(density=error(a, y).reshape(-1, 2).mean(1),
                          magnitude=error(m, gradient(y)).reshape(-1, 2).mean(1),
                          response=((dy-da)**2).sum((1, 2))/(2*total),
                          gain=(da*dy).sum((1, 2))/(dy**2).sum((1, 2)))
            residual = a-y
            shared = ((residual[::2]+residual[1::2])**2).sum((1, 2))/(2*total)
            energy = (residual**2).sum((1, 2)).reshape(-1, 2).sum(1)/total
            close(shared+scores['response'], energy)
            for i, case_id in enumerate(test_ids):
                families.append(dict(subject=name, domain=domain, family=case_id,
                                     shared=shared[i], energy=energy[i], **{k: v[i] for k, v in scores.items()}))
            for key, values in scores.items():
                metric = domain+'_'+key
                summary[metric] = float(values.mean())
                for i, v in zip(test_ids, values, strict=True):
                    expected[metric, f'scene-{i}'] = v
    require(len(rows['values']) == len(recorded) and recorded.keys() == expected.keys(), 'Bad panel.')
    close(list(recorded.values()), [expected[k] for k in recorded])
    return summary


def primary(rows):
    def contrast(metric):
        d = [rows[f'paired-s{s}'][metric]-rows[f'rotated-s{s}'][metric] for s in FULL]
        half = 2.200985160082949*stdev(d)/len(d)**.5
        return dict(mean=mean(d), low=mean(d)-half, high=mean(d)+half, changes=d)
    response, density = contrast('sharp_response'), contrast('sharp_density')
    return dict(response=response, density=density, met=response['high'] < -.005 and density['high'] < .005)


@torch.no_grad()
def verify(directory, quick=False, replay=None, per_family=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    saved = products(directory)
    other = products(replay) if replay else {}
    seeds = SHORT if quick else FULL
    require(len(saved) == 1+6*len(seeds) and (not replay or saved.keys() == other.keys()), 'Wrong project.')
    data = saved['datasets/plumes', '']
    origin = 64_000_000 if quick else 61_000_000
    n, m, k = (4, 2, 4) if quick else (96, 32, 64)
    train, valid, test = [range(origin+i*10**6, origin+i*10**6+size) for i, size in enumerate((n, m, k))]
    training(data, train)
    hashes = [v for group in read(data/'scenes.json').values() for v in group.values()]
    require(len(set(hashes)) == len(hashes) == n+m+2*k, 'Initial conditions repeated or missing.')
    cal = panel(data, 'validation', valid, 'ordinary')
    cases = {domain: panel(data, 'test', test, domain) for domain in ('ordinary', 'sharp')}
    rows, repeats, families = {}, {}, []
    for seed in seeds:
        torch.manual_seed(seed)
        model = JEPA(16).eval()
        initial = hashlib.sha256(torch.nn.utils.parameters_to_vector(model.parameters()).numpy().tobytes()).hexdigest()
        steps = 8 if quick else 687
        draws = torch.randint(n*66, (steps, 4), generator=torch.Generator().manual_seed(seed+1)).numpy()
        digest = hashlib.sha256(draws.astype('<i8').tobytes()).hexdigest()
        repeats[seed] = int(np.count_nonzero(draws == np.roll(draws, 1, axis=1)))
        for arm in ARMS:
            name = f'{arm}-s{seed}'
            key = ('recipes/'+name, '')
            file = 'probe.safetensors'
            fit = read(saved[key]/'fit.json')
            require(fit['initial_sha256'] == initial and fit['draws_sha256'] == digest
                    and fit['steps'] == steps and fit['repeated_neighbors'] == repeats[seed]
                    and fit['config'] == dict(arm=arm, seed=seed, batch=8, steps=steps-2, width=16)
                    and fit['flops_per_step'] == 205848576, 'Unmatched training schedule.')
            state = load_file(saved[key]/file)
            np.testing.assert_array_equal(state['families'].numpy(), train)
            np.testing.assert_array_equal(state['calibration'].numpy(), valid)
            if replay:
                copy = load_file(other[key]/file)
                require(state.keys() == copy.keys() and all(x.dtype == copy[k].dtype and torch.equal(x, copy[k])
                        for k, x in state.items()), 'Replay weights differ.')
            model.load_state_dict({k: state[k] for k in model.state_dict()})
            ev = ('benchmarks/test', name)
            rows[name] = evaluate(saved[ev], name, model, state, cal, cases, test, families)
            if replay:
                require(read(saved[ev]/'results.json')['values'] == read(other[ev]/'results.json')['values'],
                        'Replay scores differ.')
    if per_family:
        with per_family.open('x', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(families[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(families)
    return dict(rows=rows, quick=quick, replay=bool(replay), repeated_neighbors=repeats,
                primary=None if quick else primary(rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--per-family', type=Path, help='Save per-family measurements and squared error components.')
    args = parser.parse_args()
    print(json.dumps(verify(args.outputs, args.quick, args.replay, args.per_family), indent=2, allow_nan=False))
