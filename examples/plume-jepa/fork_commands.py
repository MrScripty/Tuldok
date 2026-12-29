"""Branch the paired W37 training history at update 559. Run once per seed on trusted local data."""
import argparse
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from safetensors.torch import load_file, save_file
import torch
from torch import nn
from torch.nn import functional as F

from tuldok_log.probes import paired_error
from verify import JEPA, products, read, require
from fit_readouts import fields
from jepa import readout
from simulate import check, simulate
from verify_readouts import panel

SEEDS = (1709, 1721, 1723, 1733, 1741, 1747, 1753, 1759, 1777, 1783, 1787, 1789)
ARMS = ('paired', 'base', 'scaled', 'balanced')
FORK = 559
TEST = range(67_000_000, 67_000_064)


def sample(data, index):
    frames, actions, future = data
    scene, source, time = index // 66, index // 33 % 2, index % 33
    x = frames[scene, source, time].repeat_interleave(2, dim=0)
    window = time[:, None] + torch.arange(8)
    u = actions[scene[:, None], :, window].transpose(1, 2).flatten(0, 1)
    return x, u, future[scene, source, time].flatten(0, 1)


def backward(params, prediction, target, arm):
    def part(tensor, sign):
        return (tensor[::2] + sign * tensor[1::2]) / 2

    loss = F.smooth_l1_loss(prediction, target)
    paired = loss + 4 * F.smooth_l1_loss(part(prediction, -1), part(target, -1))
    if arm in ('paired', 'base'):
        (paired if arm == 'paired' else loss).backward()
        return None, 1.
    require(arm in ('balanced', 'scaled'), 'Unknown intervention.')
    reference = torch.autograd.grad(paired, params, retain_graph=True)
    if arm == 'balanced':
        loss = paired + 4 * F.smooth_l1_loss(part(prediction, 1), part(target, 1))
    loss.backward()
    desired = nn.utils.parameters_to_vector(reference).double().norm()
    actual = nn.utils.parameters_to_vector([p.grad for p in params]).double().norm()
    require(0 < desired < float('inf') and 0 < actual < float('inf'), 'Undefined gradient match.')
    scale = (desired / actual).item()
    for p in params:
        p.grad.mul_(scale)
    return desired.item(), scale


def update(model, optimizer, batch, arm):
    params = optimizer.param_groups[0]['params']
    before = nn.utils.parameters_to_vector(params).detach()
    x, u, y = batch
    optimizer.zero_grad(set_to_none=True)
    desired, scale = backward(params, model(x, u, True), model.encode_target(y), arm)
    norm = nn.utils.clip_grad_norm_(params, 1., error_if_nonfinite=True).item()
    if desired is not None:
        require(abs(norm / desired - 1) < 1e-5, 'Gradient norm mismatch.')
    optimizer.step()
    model.update_target()
    distance = (nn.utils.parameters_to_vector(params).detach() - before).double().norm().item()
    return dict(reference=desired, scale=scale, norm=norm, distance=distance)


def panels(folder):
    seen = read(folder/'scenes.json')
    hashes = [h for group in seen.values() for h in group.values()]
    require(len(set(hashes)) == len(hashes) == 256, 'Unexpected original family inventory.')
    result = {}
    for name, width in [('ordinary', 1.), ('sharp', .5)]:
        frames, commands = simulate(TEST, width)
        extra = {}
        check(TEST, frames, commands, extra)
        require(set(hashes).isdisjoint(extra.values()), 'Repeated initial field.')
        hashes.extend(extra.values())
        result[name] = {name: frames[:, :, [8, 16]], 'actions': commands[:, :, 8:16]}
    return result


@torch.no_grad()
def measure(model, calibration, tests, path, arm, step):
    x, u, truth = calibration
    weight, bias = readout(model(x, u, True), torch.from_numpy(truth))
    save_file(dict(model.state_dict(), density=weight, density_bias=bias), path.with_suffix('.safetensors'))
    rows, arrays = [], {}
    for domain, test in tests.items():
        features, target = fields(model, test, domain)
        predicted = features.movedim(1, -1).double() @ weight + bias
        pairs = predicted.unflatten(0, (-1, 2))
        targets = target.reshape_as(pairs)
        arrays[domain] = pairs.numpy()
        for family, p, y in zip(TEST, pairs, targets, strict=True):
            rows.append(dict(step=step, arm=arm, domain=domain, family=family, **paired_error(p, y)))
    np.savez(path.with_suffix('.npz'), **arrays)
    return rows


def write(path, rows):
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def run(outputs, seed, out):
    saved = products(outputs)
    data = saved['datasets/plumes', '']
    recipe = saved[f'recipes/paired-s{seed}', '']
    fit = read(recipe/'fit.json')
    require(fit['config'] == dict(arm='paired', batch=8, width=16, steps=685, seed=seed),
            'Expected a full paired W37 run.')
    with np.load(data/'train.npz') as train:
        np.testing.assert_array_equal(train['ids'], range(61_000_000, 61_000_096))
        inputs = [torch.from_numpy(train[key]) for key in ('frames', 'actions', 'future')]
    calibration = panel(data, 'validation', range(62_000_000, 62_000_032), 'ordinary')
    tests = panels(data)
    torch.manual_seed(seed)
    model = JEPA(16)
    opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=.001, foreach=False)
    draws = torch.randint(96*66, (687, 4), generator=torch.Generator().manual_seed(seed+1))
    require(hashlib.sha256(draws.numpy().astype('<i8').tobytes()).hexdigest() == fit['draws_sha256'],
            'Wrong sample schedule.')
    out.mkdir()
    np.save(out/'draws.npy', draws.numpy())
    for index in draws[:FORK]:
        update(model, opt, sample(inputs, index), 'paired')
    rows = measure(model, calibration, tests, out/'start', 'start', FORK)
    # Keep optimizer tensors by parameter name alongside the model at the fork.
    moments = {f'{name}.{key}': value for name, p in model.named_parameters() if p.requires_grad
               for key, value in opt.state[p].items()}
    save_file(moments, out/'adam.safetensors')
    updates = []
    for arm in ARMS:
        branch, optimizer = deepcopy((model, opt))
        for step, index in enumerate(draws[FORK:], FORK + 1):
            info = update(branch, optimizer, sample(inputs, index), arm)
            updates.append(dict(arm=arm, step=step, **info))
            if step in (560, 575, 687):
                rows.extend(measure(branch, calibration, tests, out/f'{arm}-{step}', arm, step))
        if arm == 'paired':
            original = load_file(recipe/'probe.safetensors')
            for name, value in load_file(out/'paired-687.safetensors').items():
                require(value.dtype == original[name].dtype and torch.equal(value, original[name]),
                        f'Endpoint mismatch in {name}.')
    write(out/'updates.csv', updates)
    write(out/'cases.csv', rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('seed', type=int, choices=SEEDS)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(args.outputs, args.seed, args.destination)
