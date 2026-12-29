"""Independent families for a test of input and target scaling."""
import json
from pathlib import Path
import sys

import numpy as np

from readout_data import COUNTS, QUICK
from simulate import FORK, check, simulate


def build(out, quick):
    out.mkdir(exist_ok=True)
    ordinary, sharp = {}, {}
    start = 44_000_000 if quick else 41_000_000
    for index, (split, count) in enumerate((QUICK if quick else COUNTS).items()):
        ids = np.arange(count) + start + index*1_000_000
        frames, actions = simulate(ids)
        check(ids, frames, actions, ordinary)
        if split == 'train':
            np.savez(out/'train.npz', ids=ids, frames=frames, actions=actions)
            continue
        times = [FORK, FORK+8]
        panel = dict(ids=ids, actions=actions[:, :, FORK:FORK+8], ordinary=frames[:, :, times])
        if split == 'test':
            shifted, commands = simulate(ids, .5)
            check(ids, shifted, commands, sharp)
            np.testing.assert_array_equal(actions, commands)
            if set(ordinary.values()).intersection(sharp.values()):
                raise ValueError('Repeated initial field across domains.')
            panel['sharp'] = shifted[:, :, times]
        np.savez(out/(split+'.npz'), **panel)
    (out/'scenes.json').write_text(json.dumps(dict(ordinary=ordinary, sharp=sharp)))


if __name__ == '__main__':
    build(Path(sys.argv[2]), sys.argv[1] == 'quick')
