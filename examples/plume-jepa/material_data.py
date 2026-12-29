"""W29. Pair the shape of one initial plume field with the total density of another."""
import json
from pathlib import Path
import sys

import numpy as np

from readout_data import build
from simulate import check, setup, step


def panel(ids, geometry, amount):
    base = [setup(int(i), 1. if geometry == 'wide' else .5) for i in ids]
    initial, commands = map(np.stack, zip(*base, strict=True))
    if geometry != amount:
        totals = [setup(int(i), 1. if amount == 'wide' else .5)[0].sum() for i in ids]
        initial *= (np.asarray(totals)/initial.sum((1, 2)))[:, None, None]
    field = np.broadcast_to(initial[:, None], commands.shape[:2]+initial.shape[1:])
    frames = [field]
    for velocity in commands.transpose(2, 0, 1, 3, 4, 5):
        frames.append(step(frames[-1], velocity))
    return np.stack(frames, axis=2).astype('f4'), commands.astype('f4')


def make(out, quick):
    build(out, quick)
    with np.load(out/'train.npz') as raw:
        ids, actions = raw['ids'], raw['actions']
    folder = out/'train'
    folder.mkdir()
    (out/'train.npz').rename(folder/'wide-wide.npz')
    scenes = json.loads((out/'scenes.json').read_bytes())
    for geometry, amount in [('narrow', 'narrow'), ('wide', 'narrow'), ('narrow', 'wide')]:
        frames, commands = panel(ids, geometry, amount)
        name = geometry+'-'+amount
        check(ids, frames, commands, scenes.setdefault(name, {}))
        np.testing.assert_array_equal(commands, actions)
        np.savez(folder/(name+'.npz'), ids=ids, frames=frames, actions=actions)
    hashes = [v for table in scenes.values() for v in table.values()]
    if len(set(hashes)) != len(hashes):
        raise ValueError('Repeated initial fields across panels.')
    (out/'scenes.json').write_text(json.dumps(scenes, indent=2))


if __name__ == '__main__':
    make(Path(sys.argv[2]), sys.argv[1] == 'quick')
