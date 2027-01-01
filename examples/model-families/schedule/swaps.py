"""Post hoc diagnostic. Read only a trusted, verified schedule export."""
from collections import defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import sys

import numpy as np


def swaps(zero, once, gains):
    groups = defaultdict(list)
    for i in range(len(gains)):
        changes = np.flatnonzero(zero[i] != once[i])
        if len(changes):
            groups[tuple(zero[i])].append((i, int(changes[0])))
    choices = flips = 0
    changes = []
    for members in groups.values():
        for (i, t), (j, u) in combinations(members, 2):
            if t == u:
                continue
            choices += 1
            flips += int(min(gains[i, t], gains[j, u]) > 0 > max(gains[i, u], gains[j, t]))
            # Each alternative time occurs with probability 1/group size on either start.
            changes.append((gains[i, t]+gains[j, u]-gains[i, u]-gains[j, t])/len(members))
    return choices, flips, math.fsum(changes)/len(gains)


def count(outputs, report):
    rows = []
    for seed in range(201, 233):
        run = report['records'][f'timing-clock-{seed}']['evaluation']
        with np.load(outputs/run/'episodes.npz') as data:
            choices, flips, effect = swaps(data['zero'], data['once'], data['gains'])
        target = report['summary']['clock']['signed']['effect']['by_seed'][seed-201]
        if abs(effect-target) > 1e-12:
            raise ValueError('Swaps disagree with the permutation expectation.')
        rows.append(dict(seed=seed, choices=choices, flips=flips))
    return dict(choices=sum(r['choices'] for r in rows), flips=sum(r['flips'] for r in rows), rows=rows)


if __name__ == '__main__':
    print(json.dumps(count(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_bytes())), indent=2))
