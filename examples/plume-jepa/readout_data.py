"""New training, calibration and paired test families for the readout replication."""
import json
from pathlib import Path
import sys

import numpy as np

from simulate import FORK, check, simulate

COUNTS = dict(train=96, validation=32, test=64)
QUICK = dict(train=4, validation=2, test=4)


def build(out, quick, training_width=False, original=False):
    out.mkdir(exist_ok=True)
    ordinary, sharp = {}, {}
    start = 9_000_000 if quick else 6_000_000
    if original and not quick:
        start = 3_000_000
    for split, count in (QUICK if quick else COUNTS).items():
        ids = np.arange(start, start + count)
        if original and not quick and split == 'train':
            ids = np.random.default_rng(741).permutation(120)[:count]
        start += 1_000_000
        frames, actions = simulate(ids)
        check(ids, frames, actions, ordinary)
        if split == 'train':
            training = dict(ids=ids, frames=frames, actions=actions)
            if training_width:
                shifted, commands = simulate(ids, width_scale=0.5)
                check(ids, shifted, commands, sharp)
                if not np.array_equal(commands, actions):
                    raise ValueError('Training commands changed with plume width.')
                training['narrow'] = shifted
            np.savez(out/'train.npz', **training)
            continue
        panel = dict(ids=ids, ordinary=frames[:, :, [FORK, FORK+8]], actions=actions[:, :, FORK:FORK+8])
        if split == 'test':
            shifted, commands = simulate(ids, width_scale=0.5)
            check(ids, shifted, commands, sharp)
            if not np.array_equal(commands, actions) or set(ordinary.values()).intersection(sharp.values()):
                raise ValueError('Keep actions paired and initial states distinct.')
            panel['sharp'] = shifted[:, :, [FORK, FORK+8]]
        np.savez(out/(split+'.npz'), **panel)
    (out/'scenes.json').write_text(json.dumps(dict(ordinary=ordinary, sharp=sharp), indent=2))


if __name__ == '__main__':
    build(Path(sys.argv[2]), sys.argv[1] == 'quick', sys.argv[3:] == ['training-width'], sys.argv[3:] == ['original'])
