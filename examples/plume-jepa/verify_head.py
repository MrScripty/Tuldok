"""Audit W49 initial tensors, first step, trajectories and paired readouts against W48."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch
from torch import nn

from verify import JEPA, products, read, require
from verify_readouts import check_model, check_training, close, gradient, panel
from prepare_head import cells


def original(seed):
    torch.manual_seed(seed)
    model = JEPA(16)
    model.head = nn.Conv2d(16, 1, 1)
    return model


def check_start(recipe, settings, train, steps):
    trace = load_file(recipe/'snapshots.safetensors')
    fit = read(recipe/'fit.json')
    require(fit['config'] == settings and fit['steps'] == steps, 'Wrong recipe settings')
    backbone = original(settings['seed'])
    backbone.head = original(settings['head']).head
    checkpoints = [0, 1, 8] if steps == 8 else [0, 1, 8, 64, 256, 698]
    require(set(trace) == {f'{i}.{k}' for i in checkpoints for k in backbone.state_dict()}, 'Wrong snapshot keys')
    require([r['step'] for r in fit['trace']] == checkpoints[1:], 'Wrong training log steps')
    final = load_file(recipe/'probe.safetensors')
    for key, tensor in backbone.state_dict().items():
        require(torch.equal(trace['0.'+key], tensor), 'Unexpected starting weights for '+key)
        require(torch.equal(trace[f'{steps}.{key}'], final[key]), 'Unexpected final snapshot for '+key)
    frames, actions = train
    rng = torch.Generator().manual_seed(settings['stream']+1)
    draws = torch.stack([torch.randint(len(frames)*41, (8,), generator=rng) for _ in range(steps)])
    require(sha256(draws.numpy().astype('<i8').tobytes()).hexdigest() == fit['windows_sha256'], 'Wrong stream')
    rows = [divmod(int(i), 41) for i in draws[0]]
    x = torch.stack([frames[r, t] for r, t in rows])
    u = torch.stack([actions[r, t:t+8] for r, t in rows])
    y = torch.stack([frames[r, t+8] for r, t in rows])
    prediction = backbone.head(backbone(x, u, True)).squeeze(1)
    loss = nn.functional.smooth_l1_loss(prediction, y)
    loss.backward()
    norm = nn.utils.clip_grad_norm_(backbone.parameters(), 1., error_if_nonfinite=True)
    close([loss.item(), norm.item()], [fit['trace'][0][k] for k in ('loss', 'grad')])
    # AdamW with zero initial moments, including decoupled weight decay.
    squared = 0.
    for key, param in backbone.named_parameters():
        g = param.grad
        p = param.detach()
        first = p if g is None else p*(1-1e-5) - .001*g/(g.abs()+1e-8)
        actual = trace['1.'+key]
        torch.testing.assert_close(actual, first, atol=1e-7, rtol=0)
        squared += (actual.double()-p.double()).square().sum().item()
    return trace, checkpoints, dict(loss=loss.item(), norm=norm.item(), update_l2=squared**.5)


@torch.no_grad()
def trajectory(trace, checkpoints, calibration, sharp):
    model = JEPA(16).eval()
    x, u, density = calibration
    frames, actions, target = sharp
    truth = gradient(target)
    result = {}
    for i in checkpoints:
        model.load_state_dict({k: trace[f'{i}.{k}'] for k in model.state_dict()})
        features = model(x, u, True).movedim(1, -1).reshape(-1, 16).numpy().astype('f8')
        design = np.vstack([np.column_stack([features, np.ones(len(features))]), .1*np.eye(16, 17)])
        w = np.linalg.lstsq(design, np.r_[density.ravel(), np.zeros(16)], rcond=None)[0]
        predicted = model(frames, actions, True).movedim(1, -1).numpy().astype('f8') @ w[:-1] + w[-1]
        errors = np.linalg.norm(gradient(predicted)-truth, axis=(1, 2))/np.linalg.norm(truth, axis=(1, 2))
        result[str(i)] = float(errors.reshape(-1, 2).mean(axis=1).mean())
    return result


def errors(path, ids):
    with np.load(path/'fields.npz') as saved:
        np.testing.assert_array_equal(ids, saved['ids'])
        result = {}
        for domain in ('sharp', 'ordinary'):
            y = saved[domain+'_truth']
            scale = np.linalg.norm(y, axis=(1, 2))
            for method in ('density', 'magnitude'):
                e = np.linalg.norm(saved[domain+'_'+method]-y, axis=(1, 2))/scale
                require(np.isfinite(e).all(), 'Nonfinite prediction error')
                result[domain, method] = e.reshape(-1, 2).mean(axis=1)
        return result


def check_same(runs, name, previous, old, snapshots=False):
    for file in (['probe', 'snapshots'] if snapshots else ['probe']):
        a, b = [load_file(source['recipes/'+key, '']/(file+'.safetensors'))
                for source, key in ((runs, name), (previous, old))]
        require(a.keys() == b.keys() and all(torch.equal(a[k], b[k]) for k in a), 'Different '+file+' for '+name)
    with (np.load(runs['benchmarks/test', name]/'fields.npz') as a,
          np.load(previous['benchmarks/test', old]/'fields.npz') as b):
        require(set(a.files) == set(b.files), 'Different forecast inventory')
        for key in a.files:
            np.testing.assert_array_equal(a[key], b[key])


def update_alignment(deltas):
    """Exploratory first-step comparisons with a common starting backbone."""
    def cosine(a, b):
        require(bool(a.norm() and b.norm()), 'Undefined cosine for a zero update')
        return float(torch.dot(a, b) / (a.norm()*b.norm()))

    return [dict(backbone=b, fixed=f,
                 change_head=cosine(deltas[b, 227, f], deltas[b, 233, f]),
                 change_stream=cosine(deltas[b, f, 227], deltas[b, f, 233]))
            for b in (227, 233) for f in (227, 233)]


def effects(scores):
    result = {}
    for stream in (227, 233):
        a, b, c, d = (scores[i, h, stream] for i in (227, 233) for h in (227, 233))
        result[str(stream)] = dict(head=[100*(a-b), 100*(c-d)], backbone=[100*(a-c), 100*(b-d)],
                                   interaction=100*((c-d)-(a-b)))
    result['passes'] = {k: min(v for s in result.values() for v in s[k]) > 5.4 for k in ('head', 'backbone')}
    return result


def verify(directory, controls, quick=False, study=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs, original_runs = products(directory), products(controls)
    previous = products(study) if study else None
    require(len(runs) == 17 and len(original_runs) == 33, 'Expected complete W49 and W48 exports')
    data = runs['datasets/plumes', '']
    prior = original_runs['datasets/plumes', '']
    for file in ('train.npz', 'validation.npz', 'test.npz'):
        require((data/file).read_bytes() == (prior/file).read_bytes(), 'W48 data mismatch')
    check_training(data, quick)
    with np.load(data/'train.npz') as archive:
        train = tuple(torch.from_numpy(archive[k]).flatten(0, 1) for k in ('frames', 'actions'))
    calibration_ids = range(10000000, 10000002) if quick else range(7000000, 7000032)
    ids = range(11000000, 11000004) if quick else range(8000000, 8000064)
    calibration = panel(data, 'validation', calibration_ids, 'ordinary')
    cases = {k: panel(data, 'test', ids, k) for k in ('ordinary', 'sharp')}
    seeds = (307, 311) if quick else (227, 233)
    steps = 8 if quick else 698
    controls_by_seed = {}
    for seed in seeds:
        for stream in seeds:
            name = f'jepa-s{seed}-w{stream}-original'
            recipe, output = original_runs['recipes/'+name, ''], original_runs['benchmarks/test', name]
            require(read(output/'results.json')['subject'] == name, 'Wrong JEPA evaluation')
            cfg = read(recipe/'fit.json')['config']
            require((cfg['seed'], cfg['stream'], cfg['order'], cfg['objective']) ==
                    (seed, stream, 'original', 'jepa'), 'Unexpected control')
            with torch.no_grad():
                check_model(recipe, output, calibration, cases, calibration_ids, ids)
            controls_by_seed[seed, stream] = errors(output, ids)
    report = dict(quick=quick, cells=[])
    scores, deltas = {}, {}
    for seed, head, stream in cells(quick):
        name = f'direct-b{seed}-h{head}-w{stream}'
        recipe, output = runs['recipes/'+name, ''], runs['benchmarks/test', name]
        require(read(output/'results.json')['subject'] == name, 'Wrong direct evaluation')
        settings = dict(seed=seed, head=head, stream=stream, steps=steps-2, width=16, batch=8,
                        conditioned=True, objective='direct')
        trace, checkpoints, first = check_start(recipe, settings, train, steps)
        deltas[seed, head, stream] = torch.cat([
            (trace['1.'+k[2:]].double()-trace[k]).flatten()
            for k in sorted(trace) if k.startswith(('0.context.', '0.predictor.'))])
        if seed == head:
            check_same(runs, name, original_runs, f'direct-s{seed}-w{stream}-original')
        if previous:
            check_same(runs, name, previous, name, snapshots=True)
        with torch.no_grad():
            means = check_model(recipe, output, calibration, cases, calibration_ids, ids)
        curve = trajectory(trace, checkpoints, calibration, cases['sharp'])
        close(curve[str(steps)], means['sharp']['density'])
        direct = errors(output, ids)
        flips = {}
        for domain in cases:
            flips[domain] = {}
            for control in seeds:
                jepa = controls_by_seed[control, stream]
                mask = ((jepa[domain, 'magnitude'] < direct[domain, 'magnitude']) &
                        (jepa[domain, 'density'] > direct[domain, 'density']))
                flips[domain][str(control)] = np.array(ids)[mask].tolist()
        report['cells'].append(dict(seed=seed, head=head, stream=stream, first=first,
                                    sharp_curve=curve, means=means, flips=flips))
        scores[seed, head, stream] = means['sharp']['density']
    if not quick:
        report['effects'] = effects(scores)
        report['exploratory_first_update'] = update_alignment(deltas)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('controls', type=Path, help='matching quick or full W48 export')
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--study', type=Path, help='require replay equality with this W49 export')
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, allow_nan=False))
