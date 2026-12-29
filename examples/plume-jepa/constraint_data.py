"""Paired histories with independent training, calibration and test families for W33."""
import json
from pathlib import Path
import sys

import numpy as np

from readout_data import COUNTS, QUICK
from simulate import FORK, check, simulate


def build(folder, quick):
    folder.mkdir(exist_ok=True)
    start = 54_000_000 if quick else 51_000_000
    hashes = dict(ordinary={}, sharp={})
    for index, (split, n) in enumerate((QUICK if quick else COUNTS).items()):
        ids = np.arange(n) + start + index*1_000_000
        frames, commands = simulate(ids)
        check(ids, frames, commands, hashes['ordinary'])
        if split == 'train':
            np.savez(folder/'train.npz', ids=ids, frames=frames, actions=commands)
            continue
        times = [FORK, FORK+8]
        data = dict(ids=ids, actions=commands[:, :, FORK:FORK+8], ordinary=frames[:, :, times])
        if split == 'test':
            sharp, velocities = simulate(ids, .5)
            check(ids, sharp, velocities, hashes['sharp'])
            np.testing.assert_array_equal(commands, velocities)
            data['sharp'] = sharp[:, :, times]
            data['sink'] = data['sharp'].copy()
            data['sink'][:, :, 1] *= .75
        np.savez(folder/(split+'.npz'), **data)
    if set(hashes['ordinary'].values()).intersection(hashes['sharp'].values()):
        raise ValueError('Repeated initial density across domains.')
    (folder/'scenes.json').write_text(json.dumps(hashes))


if __name__ == '__main__':
    build(Path(sys.argv[2]), sys.argv[1] == 'quick')
