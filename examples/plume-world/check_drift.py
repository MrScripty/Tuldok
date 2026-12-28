"""Calculate the viewer's expected answers from the raw simulator and stored prediction files."""
import argparse
import json
from pathlib import Path

import numpy as np

from tuldok_project import v1
from verify import products, read


def answers(root, seed):
    report = v1.matrix(root / 'project', read(root / 'design.json'), finalist='scatter', report=True)
    with v1.Project(root / 'project') as client:
        paths, dataset = products(client)
    with np.load(dataset / 'test.npz') as data:
        ids, real, actions = data['ids'], data['frames'], data['actions']
    records = []
    for j, scene in enumerate(ids):
        for branch in (0, 1):
            state = real[j, branch].astype(float)
            initial = state[0].sum()
            for rule in ('gather', 'scatter'):
                run = report['runs'][f'plume-{rule}-s{seed}']
                path = paths[run] / f'predicted-{2*j+branch}.npy'
                pred = np.load(path).astype(float)
                total = pred.sum(axis=(0, 1))
                breach = np.flatnonzero(abs(total-initial) > 0.01*initial)
                first = int(breach[0]+1) if len(breach) else None
                samples = []
                for k in range(1, 49):
                    delta = pred[:, :, k-1] - state[k]
                    y, x = map(int, np.argwhere(abs(delta) == abs(delta).max())[0])
                    samples.append([x, y, delta[y, x], *actions[j, branch, k-1, y, x].astype(float)])
                records.append(dict(scene=int(scene), branch=branch, rule=rule, first=first, samples=samples))
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--seed', type=int, required=True)
    args = parser.parse_args()
    print(json.dumps(answers(args.root, args.seed), allow_nan=False, separators=(',', ':')))
