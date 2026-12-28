"""Learn signed quarter turns with a linear model and two input representations."""
import argparse
import json
from pathlib import Path
import random

import jax
import jax.numpy as jnp


def run(interaction):
    rng = random.Random(17)
    samples = [(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.choice([-1, 1])) for _ in range(320)]
    state = jnp.array(samples, dtype=jnp.float32)
    xy, action = state[:, :2], state[:, 2:]
    targets = xy[:, ::-1] * jnp.array([-1, 1]) * action

    def predict(weights, points, signs):
        features = jnp.concatenate([points * signs if interaction else points, signs], axis=1)
        return jnp.matmul(features, weights, precision=jax.lax.Precision.HIGHEST)

    def loss(weights):
        return jnp.mean((predict(weights, xy[:256], action[:256]) - targets[:256]) ** 2)

    @jax.jit
    def update(weights, _):
        error, gradient = jax.value_and_grad(loss)(weights)
        return weights - 0.25 * gradient, error

    weights, losses = jax.lax.scan(update, jnp.zeros((3, 2), dtype=jnp.float32), None, length=128)
    point = xy[256:]
    errors = []
    for _ in range(16):
        point = predict(weights, point, action[256:])
        errors.append(jnp.linalg.norm(point - targets[256:], axis=1))
        targets = targets[:, ::-1] * jnp.array([-1, 1]) * action
    return dict(interaction=interaction, platform=weights.device.platform, weights=weights.tolist(),
                losses=losses.tolist(), errors=jnp.stack(errors).tolist())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', choices=['cpu', 'cuda'], required=True)
    parser.add_argument('--features', choices=['linear', 'interaction'], required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    with jax.default_device(jax.local_devices(backend=args.device)[0]):
        result = run(args.features == 'interaction')
    if result['platform'] != {'cpu': 'cpu', 'cuda': 'gpu'}[args.device]:
        raise RuntimeError('Weights are on the wrong device')
    with args.out.open('x') as stream:
        json.dump(result, stream, allow_nan=False)
    print('Mean step-16 error', sum(result['errors'][-1]) / 64)
