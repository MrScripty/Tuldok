"""Audit the first two direct updates, the W49 controls and every W50 forecast offline."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch
from torch import nn

from verify import JEPA, products, read, require
from verify_readouts import check_model, check_training, close, panel


def check_tensors(actual, expected):
    require(actual.keys() == expected.keys(), 'Unexpected tensor inventory')
    for name, value in actual.items():
        require(value.dtype == expected[name].dtype and torch.equal(value, expected[name]), 'Different tensor '+name)


def advance(weights, moments, head, batch):
    """Reconstruct an update from named tensors, independent of the trainer's donor selection."""
    model = JEPA(16)
    model.head = nn.Conv2d(16, 1, 1)
    model.load_state_dict({k: (head if k.startswith('head.') else weights)['value.'+k]
                           for k in model.state_dict()})
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=.001, foreach=False)
    if moments:
        for name, p in model.named_parameters():
            if p.requires_grad:
                source = head if name.startswith('head.') else moments
                optimizer.state[p] = {key: source[key+'.'+name].clone() for key in ('step', 'exp_avg', 'exp_avg_sq')}
    x, actions, y = batch
    loss = nn.functional.smooth_l1_loss(model.head(model(x, actions, True)).squeeze(1), y)
    loss.backward()
    nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
    optimizer.step()
    result = {'value.'+name: tensor for name, tensor in model.state_dict().items()}
    for name, p in model.named_parameters():
        for key, tensor in optimizer.state.get(p, {}).items():
            result[key+'.'+name] = tensor
    return result


def block_inputs(train, earlier, seeds, seed, stream, steps):
    frames, actions = train
    rng = torch.Generator().manual_seed(stream+1)
    draws = torch.stack([torch.randint(len(frames)*41, (8,), generator=rng) for _ in range(steps)])

    def batch(indices):
        rows = [divmod(int(i), 41) for i in indices]
        return (torch.stack([frames[r, t] for r, t in rows]),
                torch.stack([actions[r, t:t+8] for r, t in rows]),
                torch.stack([frames[r, t+8] for r, t in rows]))

    donors = {}
    for head in seeds:
        tag = f'direct-b{seed}-h{head}-w{stream}'
        archive = load_file(earlier['recipes/'+tag, '']/'snapshots.safetensors')
        start = {'value.'+k[2:]: t for k, t in archive.items() if k.startswith('0.')}
        first = advance(start, None, start, batch(draws[0]))
        check_tensors({k[6:]: v for k, v in first.items() if k.startswith('value.')},
                      {k[2:]: t for k, t in archive.items() if k.startswith('1.')})
        donors[head] = first
    return donors, batch(draws[1]), sha256(draws.numpy().astype('<i8').tobytes()).hexdigest()


def check_intervention(recipe, sources, batch, w, m, h):
    selected = {}
    for key in sources[h]:
        donor = h if '.head.' in key else w if key.startswith('value.') else m
        selected[key] = sources[donor][key]
    second = advance(sources[w], sources[m], sources[h], batch)
    stages = dict(sources, selected=selected, second=second)
    expected = {f'{stage}.{k}': t for stage, tensors in stages.items() for k, t in tensors.items()}
    check_tensors(load_file(recipe/'states.safetensors'), expected)


def same(runs, name, reference, other, replay=False):
    for file in ('probe', 'states') if replay else ('probe',):
        check_tensors(load_file(runs['recipes/'+name, '']/(file+'.safetensors')),
                      load_file(reference['recipes/'+other, '']/(file+'.safetensors')))
    with (np.load(runs['benchmarks/test', name]/'fields.npz') as a,
          np.load(reference['benchmarks/test', other]/'fields.npz') as b):
        require(set(a.files) == set(b.files), 'Different forecast inventory')
        for key in a.files:
            np.testing.assert_array_equal(a[key], b[key], strict=True)


def scores(output, ids):
    with np.load(output/'fields.npz') as data:
        np.testing.assert_array_equal(data['ids'], ids)
        result = {}
        for domain in ('ordinary', 'sharp'):
            truth = data[domain+'_truth']
            for route in ('density', 'magnitude'):
                err = np.linalg.norm(truth-data[domain+'_'+route], axis=(1, 2))/np.linalg.norm(truth, axis=(1, 2))
                require(np.isfinite(err).all(), 'Invalid forecast')
                result[domain, route] = err.reshape(-1, 2).mean(axis=1)
        return result


def effects(errors):
    """Bit order is backbone weights, backbone moments, head with moments."""
    whole = errors['000']-errors['111']
    update = errors['000']-errors['110']
    head = errors['000']-errors['001']
    require(whole > 0, 'No positive full effect')
    return dict(full=whole, update=update, head=head, interaction=whole-update-head,
                weights=errors['000']-errors['100'], moments=errors['000']-errors['010'],
                update_majority=update > whole/2, head_majority=head > whole/2)


def verify(directory, heads, controls, quick=False, study=None):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs, older, jepa = map(products, (directory, heads, controls))
    require((len(runs), len(older), len(jepa)) == (65, 17, 33), 'Require full W50, W49 and W48 exports')
    previous = products(study) if study else None
    if previous is not None:
        require(previous.keys() == runs.keys(), 'Different replay inventory')
    dataset = runs['datasets/plumes', '']
    for file in ('train.npz', 'validation.npz', 'test.npz'):
        for source in (older, jepa):
            require((dataset/file).read_bytes() == (source['datasets/plumes', '']/file).read_bytes(), 'Changed data')
    check_training(dataset, quick)
    with np.load(dataset/'train.npz') as data:
        train = tuple(torch.from_numpy(data[k]).flatten(0, 1) for k in ('frames', 'actions'))
    seeds = [307, 311] if quick else [227, 233]
    steps = 8 if quick else 698
    train_ids = range(10000000, 10000002) if quick else range(7000000, 7000032)
    ids = range(11000000, 11000004) if quick else range(8000000, 8000064)
    calibration = panel(dataset, 'validation', train_ids, 'ordinary')
    cases = {key: panel(dataset, 'test', ids, key) for key in ('ordinary', 'sharp')}
    forecasts = {}
    for seed, stream in product(seeds, repeat=2):
        tag = f'jepa-s{seed}-w{stream}-original'
        recipe, output = jepa['recipes/'+tag, ''], jepa['benchmarks/test', tag]
        cfg = read(recipe/'fit.json')['config']
        require((cfg['seed'], cfg['stream'], cfg['objective'], cfg['order']) == (seed, stream, 'jepa', 'original'),
                'Unexpected JEPA control')
        with torch.no_grad():
            check_model(recipe, output, calibration, cases, train_ids, ids)
        forecasts[seed, stream] = scores(output, ids)
    blocks = []
    for seed, stream in product(seeds, repeat=2):
        donors, batch, digest = block_inputs(train, older, seeds, seed, stream, steps)
        block = dict(seed=seed, stream=stream, cells={})
        errors = {}
        for w, m, h in product(seeds, repeat=3):
            tag = f'b{seed}-s{stream}-w{w}-m{m}-h{h}'
            key = ''.join(str(seeds.index(s)) for s in (w, m, h))
            recipe, output = runs['recipes/'+tag, ''], runs['benchmarks/test', tag]
            cfg = dict(seed=seed, stream=stream, steps=steps-2, width=16, batch=8, conditioned=True,
                       objective='direct', weights=w, moments=m, head=h, donors=seeds)
            require(read(recipe/'fit.json') == dict(config=cfg, steps=steps, computations=steps+1,
                                                    windows_sha256=digest), 'Changed training schedule or stream')
            require(read(output/'results.json')['subject'] == tag, 'Different subject')
            check_intervention(recipe, donors, batch, w, m, h)
            if w == m == h:
                same(runs, tag, older, f'direct-b{seed}-h{h}-w{stream}')
            if previous:
                same(runs, tag, previous, tag, replay=True)
            with torch.no_grad():
                means = check_model(recipe, output, calibration, cases, train_ids, ids)
            direct = scores(output, ids)
            flips = {}
            for domain in cases:
                flips[domain] = {}
                for control in seeds:
                    other = forecasts[control, stream]
                    mask = ((direct[domain, 'density'] < other[domain, 'density']) &
                            (direct[domain, 'magnitude'] > other[domain, 'magnitude']))
                    flips[domain][str(control)] = np.array(ids)[mask].tolist()
            close(means['sharp']['density'], direct['sharp', 'density'].mean())
            errors[key] = 100*float(direct['sharp', 'density'].mean())
            block['cells'][key] = dict(subject=tag, means=means, flips=flips)
        if not quick:
            block['effects'] = effects(errors)
        blocks.append(block)
    report = dict(quick=quick, blocks=blocks)
    if not quick:
        report['passes'] = {k: all(b['effects'][k+'_majority'] for b in blocks) for k in ('update', 'head')}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('directory', 'heads', 'controls'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--study', type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, allow_nan=False))
