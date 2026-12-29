"""Simulate both command sequences from each sampled state after the shared prefix."""
import json
from pathlib import Path
import sys

import numpy as np

from readout_data import COUNTS, QUICK
from simulate import FORK, check, simulate, step


def paired_futures(frames, actions):
    first = frames[:, :, FORK:-8]
    # Axis 1 selects the observed trajectory. Axis 3 selects the future commands.
    future = np.repeat(first[:, :, :, None], 2, axis=3)
    for offset in range(8):
        commands = actions[:, :, FORK+offset:FORK+offset+first.shape[2]].swapaxes(1, 2)
        future = step(future, commands[:, None])
    return future


def build(out, quick):
    out.mkdir(exist_ok=True)
    origin = 64_000_000 if quick else 61_000_000
    history = dict(ordinary={}, sharp={})
    for i, (split, n) in enumerate((QUICK if quick else COUNTS).items()):
        ids = np.arange(n)+origin+i*1_000_000
        frames, actions = simulate(ids)
        check(ids, frames, actions, history['ordinary'])
        if split == 'train':
            future = paired_futures(frames, actions)
            np.savez(out/'train.npz', ids=ids, frames=frames[:, :, FORK:-8],
                     actions=actions[:, :, FORK:], future=future)
            continue
        panel = dict(ids=ids, ordinary=frames[:, :, [FORK, FORK+8]], actions=actions[:, :, FORK:FORK+8])
        if split == 'test':
            sharp, commands = simulate(ids, .5)
            check(ids, sharp, commands, history['sharp'])
            np.testing.assert_array_equal(actions, commands)
            panel['sharp'] = sharp[:, :, [FORK, FORK+8]]
        np.savez(out/(split+'.npz'), **panel)
    if set(history['ordinary'].values()).intersection(history['sharp'].values()):
        raise ValueError('Repeated initial state across domains.')
    (out/'scenes.json').write_text(json.dumps(history))


if __name__ == '__main__':
    build(Path(sys.argv[2]), sys.argv[1] == 'quick')
