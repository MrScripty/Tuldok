"""After verify.py, check the proposals that each hybrid observation would elicit."""
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from verify import coast, describe


def partition(data, weights):
    commands = data['zero'][:512]
    x, v = data['states'][:512].T
    _, group, counts = np.unique(commands, axis=0, return_inverse=True, return_counts=True)
    i, j = np.nonzero(group[:, None] == group[None, :])
    weight = 1/(512*counts[group[i]])
    same = np.ones(len(i), dtype=bool)
    for action in commands.T:
        for pos, vel in ((i, j), (j, i)):
            active, direction = coast.command(weights, x[pos], v[vel], 0.)
            same &= (active*direction == action[i])
        v = .9*v+.045*action.astype(np.float32)
        x = x+v
    assert same[i == j].all()
    gains = np.column_stack([data['gains'], np.zeros(512)])
    position, velocity = data['position'], data['velocity']
    # Reversing the ordered pair exchanges the two hybrid observations.
    reverse = np.lexsort((i, j))
    np.testing.assert_array_equal(i[reverse], j)
    np.testing.assert_array_equal(j[reverse], i)
    np.testing.assert_array_equal(position[reverse], velocity)
    np.testing.assert_array_equal(same[reverse], same)
    difference = gains[i, velocity]-gains[i, position]
    result = {}
    for key, mask in [('same', same), ('different', ~same)]:
        result[key] = dict(mass=math.fsum(weight[mask]), other=math.fsum(weight[mask & (i != j)]),
                           changed=math.fsum(weight[mask & (velocity != position)]),
                           effect=math.fsum(weight[mask]*difference[mask]))
    return result


def inspect(outputs, report):
    torch.set_num_threads(1)
    rows = []
    reference = report['summary']['clock']['effects']['excess_position_loss']['by_seed']
    for seed, value in zip(range(201, 233), reference, strict=True):
        record = report['records'][f'timing-clock-{seed}']
        weights = load_file(outputs/record['fit']/'model.safetensors')
        with np.load(outputs/record['evaluation']/'episodes.npz') as data:
            result = partition(data, weights)
        assert abs(sum(part['effect'] for part in result.values())-value) < 1e-12
        assert abs(sum(part['mass'] for part in result.values())-1) < 1e-12
        rows.append(result)
    return {key: {name: describe([row[key][name] for row in rows]) for name in rows[0][key]}
            for key in rows[0]}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    print(json.dumps(inspect(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_bytes())),
                     indent=2, allow_nan=False))
