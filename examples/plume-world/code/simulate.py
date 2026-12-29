"""A periodic scalar transport simulator. Divide complete scenes before extracting training windows."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

SIZE = 24
STEPS = 48
FORK = 8
COUNTS = {'train': 96, 'validation': 12, 'test': 12}
SEED = 43119


def setup(scene, width_scale=1.0):
    """Random density and two commanded velocity sequences. The first eight commands are shared."""
    rng = np.random.default_rng(np.random.SeedSequence([SEED, scene]))
    y, x = np.indices((SIZE, SIZE))
    initial = np.zeros((SIZE, SIZE))
    for _ in range(4):
        cx, cy = rng.uniform(0, SIZE, 2)
        dx = (x - cx + SIZE/2) % SIZE - SIZE/2
        dy = (y - cy + SIZE/2) % SIZE - SIZE/2
        sigma = width_scale * rng.uniform(1, 3)
        initial += rng.uniform(0.3, 1) * np.exp(-(dx*dx + dy*dy) / (2*sigma**2))
    initial /= initial.max()
    phase = rng.uniform(0, 2*np.pi, 6)
    t = np.arange(STEPS)[:, None, None]
    x, y = x * 2*np.pi/SIZE, y * 2*np.pi/SIZE
    base_u = 0.12*np.sin(x + phase[0] + t/18) + 0.06*np.cos(y + phase[1] - t/15)
    base_v = 0.12*np.cos(y + phase[2] - t/16) + 0.06*np.sin(x + phase[3] + t/17)
    direction = phase[4] + t/22 + 0.3*np.sin(t/7 + phase[5])
    sign = np.where((t >= FORK) & (np.arange(2)[:, None, None, None] == 1), -1., 1.)
    u = base_u + 0.16 * sign * np.cos(direction)
    v = base_v + 0.16 * sign * np.sin(direction)
    return initial, np.stack([u, v], axis=-1)


def step(rho, velocity):
    """Explicit finite volume update via signed flux through right and lower faces."""
    diffusion = (0.015 + 0.03 * rho / (1 + rho)) * rho
    result = rho.copy()
    for axis, speed in [(-1, velocity[..., 0]), (-2, velocity[..., 1])]:
        forward = np.maximum(speed, 0)*rho + diffusion
        reverse = np.maximum(-speed, 0)*rho + diffusion
        flux = forward - np.roll(reverse, -1, axis)
        result += np.roll(flux, 1, axis) - flux
    return result


def simulate(scenes, width_scale=1.0):
    inputs = [setup(int(scene), width_scale) for scene in scenes]
    initial, actions = map(np.stack, zip(*inputs, strict=True))
    density = np.broadcast_to(initial[:, None], (len(scenes), 2, SIZE, SIZE))
    frames = [density]
    for action in actions.transpose(2, 0, 1, 3, 4, 5):
        frames.append(step(frames[-1], action))
    return np.stack(frames, axis=2).astype('f4'), actions.astype('f4')


def check(families, frames, actions, seen):
    n = len(families)
    if frames.shape != (n, 2, STEPS+1, SIZE, SIZE) or actions.shape != (n, 2, STEPS, SIZE, SIZE, 2):
        raise ValueError('Incomplete families or malformed field dimensions.')
    if not np.isfinite(frames).all() or not np.isfinite(actions).all() or frames.min() < 0 or abs(actions).max() > 0.341:
        raise ValueError('Invalid simulator state or command.')
    if not (np.array_equal(frames[:, 0, :FORK+1], frames[:, 1, :FORK+1])
            and np.array_equal(actions[:, 0, :FORK], actions[:, 1, :FORK])
            and (actions[:, 0, FORK:] != actions[:, 1, FORK:]).any(axis=(2, 3, 4)).all()):
        raise ValueError('Paired histories or branching commands are inconsistent.')
    for scene, initial in zip(families, frames[:, 0, 0], strict=True):
        digest = hashlib.sha256(initial.tobytes()).hexdigest()
        if int(scene) in seen or digest in seen.values():
            raise ValueError('Duplicate family or initial state across trajectories.')
        seen[int(scene)] = digest


def build(destination):
    order = np.random.default_rng(741).permutation(sum(COUNTS.values()))
    destination.mkdir(exist_ok=True)
    start, seen, splits = 0, {}, {}
    for key, count in COUNTS.items():
        ids = order[start:start+count]
        start += count
        frames, actions = simulate(ids)
        check(ids, frames, actions, seen)
        splits[key] = ids.tolist()
        np.savez(destination / (key + '.npz'), ids=ids, frames=frames, actions=actions)
    info = dict(splits=splits, seed=SEED, initial_sha256=seen, fork=FORK, steps=STEPS, size=SIZE)
    (destination / 'scenes.json').write_text(json.dumps(info, indent=2))
    print(COUNTS)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
