"""W74 follow-up. Can one constant per fit reproduce the empty-field correction?"""
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from verify import JEPA, error, products, require
from verify_readouts import SEEDS, gradient
from material_response import observations
from simulate import step

METHODS = ('original', 'full_field', 'spatial_mean', 'constant')


def check_one(net, weights, frame, commands, truth, fraction):
    def predict(field, actions):
        h = net(field, actions, True).movedim(1, -1).double()
        return (h @ weights['magnitude'] + weights['magnitude_bias']).numpy()

    raw = predict(frame, commands)
    blank = predict(torch.zeros_like(frame), commands)
    constant = predict(torch.zeros_like(frame[:1]), torch.zeros_like(commands[:1]))
    np.testing.assert_allclose(constant, constant.mean(), atol=1e-6, rtol=0)
    offsets = (0, blank, blank.mean((-2, -1), keepdims=True), constant.mean())
    return np.stack([error(raw-(1-fraction)*offset, truth) for offset in offsets])


@torch.no_grad()
def check(replication, export):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    runs = products(replication)
    root = products(export)['steps/response', '']
    with np.load(root/'errors.npz') as archive:
        np.testing.assert_array_equal(archive['seeds'], SEEDS)
        np.testing.assert_array_equal(archive['ids'], np.r_[183_000_000:183_000_256, 197_000_000:197_000_256])
        np.testing.assert_equal(archive['levels'][-1], 'matched')
        scales = archive['scales'][-1]
        reference = archive['scores'][-1, :, :, :, 0]
    losses = np.empty((12, 2, 4, 512, 2))
    for start in range(0, 512, 64):
        section = slice(start, start+64)
        ids = np.r_[183_000_000:183_000_256, 197_000_000:197_000_256][section]
        normal, u = observations(ids.tolist(), 1.)
        fraction = np.repeat(scales[section], 2)[:, None, None]
        rho = np.repeat(normal[:, None], 2, axis=1)*scales[section, None, None, None]
        x = torch.tensor(rho, dtype=torch.float32).flatten(0, 1)
        commands = torch.tensor(u[:, :, 8:16], dtype=torch.float32).flatten(0, 1)
        for t in range(8, 16):
            rho = step(rho, u[:, :, t])
        truth = gradient(rho.reshape(-1, 24, 24).astype('f4').astype('f8'))
        for i, seed in enumerate(SEEDS):
            for j, arm in enumerate(('direct', 'jepa')):
                weights = load_file(runs[f'recipes/{arm}-s{seed}', '']/'probe.safetensors')
                net = JEPA(16).eval()
                net.load_state_dict({k: weights[k] for k in net.state_dict()})
                scores = check_one(net, weights, x, commands, truth, fraction)
                losses[i, j, :, section] = scores.reshape(4, 64, 2)
    require(np.isfinite(losses).all(), 'Nonfinite errors.')
    np.testing.assert_allclose(losses[:, :, :2], reference[:, :, [3, 2]], rtol=0, atol=1e-9)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('panel method direct jepa gap direct_improved jepa_improved'.split())
    for name, block in zip(('previous', 'fresh'), np.split(losses, 2, axis=-2), strict=True):
        by_fit = 100*block.mean((-2, -1))
        for k, method in enumerate(METHODS):
            direct, jepa = by_fit[:, :, k].mean(0)
            better = (by_fit[:, :, k] < by_fit[:, :, 0]).sum(0)
            writer.writerow([name, method, direct, jepa, direct-jepa, *better])


if __name__ == '__main__':
    check(*map(Path, sys.argv[1:]))
