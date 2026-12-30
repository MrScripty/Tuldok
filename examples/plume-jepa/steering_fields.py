"""W57. Fork a common step-8 history into two commanded futures and a physical neutral control."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from jepa import JEPA
from simulate import setup, step


def panel(ids, scale, seen):
    initial, actions = map(np.stack, zip(*(setup(int(i), scale) for i in ids), strict=True))
    for field in initial:
        digest = sha256(field.astype('f4').tobytes()).hexdigest()
        if digest in seen:
            raise ValueError('Repeated initial field.')
        seen.add(digest)
    rho = initial
    np.testing.assert_array_equal(actions[:, 0, :8], actions[:, 1, :8])
    for t in range(8):
        rho = step(rho, actions[:, 0, t])
    commands = actions[:, :, 8:16]
    commands = np.concatenate([commands, commands.mean(1, keepdims=True)], axis=1)
    future = np.repeat(rho[:, None], 3, axis=1)
    for t in range(8):
        future = step(future, commands[:, :, t])
    np.testing.assert_allclose(future.sum((-2, -1)), np.repeat(rho.sum((-2, -1))[:, None], 3, axis=1))
    return rho.astype('f4'), commands.astype('f4'), future.astype('f4').astype('f8')


@torch.no_grad()
def predict(frozen, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    info = json.loads((frozen/'panels.json').read_bytes())
    seen = set(info['previous'])
    ids = np.arange(93_000_000, 93_000_064)
    arrays = dict(ids=ids)
    shared = None
    for width, scale in [('ordinary', 1.), ('sharp', .5)]:
        start, actions, arrays[width] = panel(ids, scale, seen)
        if shared is not None:
            np.testing.assert_array_equal(shared, actions)
        shared = actions
        x = torch.from_numpy(start).repeat_interleave(3, 0)
        u = torch.from_numpy(actions).flatten(0, 1)
        for cohort, seeds in info['seeds'].items():
            arrays[cohort] = seeds
            for seed in seeds:
                for arm in ('direct', 'jepa'):
                    state = load_file(frozen/f'{cohort}-{seed}-{arm}.safetensors')
                    model = JEPA(16).eval()
                    model.load_state_dict({k: state[k] for k in model.state_dict()})
                    features = model(x, u, True).movedim(1, -1).double()
                    for name in ('density', 'magnitude'):
                        field = features @ state[name] + state[name+'_bias']
                        arrays[f'{width}/{cohort}/{seed}/{arm}/{name}'] = field.numpy().reshape(len(ids), 3, 24, 24)
    np.savez(output/'forecasts.npz', **arrays)


if __name__ == '__main__':
    predict(Path(sys.argv[1]), Path(sys.argv[2]))
