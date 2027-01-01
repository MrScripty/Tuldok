"""Exploratory split of the verified trajectories before and after the prediction window."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np


def costs(states, actions):
    x, v = states.T
    positions, losses = [], []
    for action in actions.astype(np.float32).T:
        positions.append(x)
        v = .9*v+.045*action
        x = x+v
        losses.append(x*x+.4*(v*v)+.002*(action*action))
    return np.stack(positions, 1), np.stack(losses, 1).astype(float)


def events(arrays, number):
    def get(key):
        return arrays[f'{number}_{key}'][:512]

    step = get('cheap_offer')
    index = np.flatnonzero(step < 10)
    when = step[index]
    original = get('intact_actions')
    position, before = costs(get('states'), original)
    _, after = costs(get('states'), get('cheap_actions'))
    delta = (before-after)[index]
    t = np.arange(10)
    assert not delta[t < when[:, None]].any()
    short = np.where(t < when[:, None]+2, delta, 0).sum(1)
    accepted = get('lookahead_first')[index] == when
    np.testing.assert_array_equal(accepted, short > 0)
    direction = np.sign((position*original)[index, when])
    return accepted, direction, short, delta.sum(1)-short


def split(samples):
    accepted, direction, short, later = [np.concatenate(group) for group in zip(*samples, strict=True)]
    result = {}
    for label, mask in [('accepted', accepted), ('blocked', ~accepted)]:
        groups = {}
        for name, part in [('all', mask), ('toward', direction < 0), ('away', direction > 0), ('zero', direction == 0)]:
            keep = mask & part
            initial, rest = short[keep], later[keep]
            net = initial+rest
            groups[name] = dict(count=len(net), initial=float(initial.sum()), later=float(rest.sum()),
                                net=float(net.sum()), helped=int((net > 0).sum()), hurt=int((net < 0).sum()),
                                reversed=int((initial*net < 0).sum()))
        result[label] = groups
    return result


def inspect(outputs, report):
    records = json.loads(report.read_bytes())['records']
    result = {}
    for arm in ('clock', 'constant'):
        samples, fits = [], {}
        for seed in range(201, 233):
            row = records[f'timing-{arm}-{seed}']
            with np.load(outputs/row['evaluation']/'episodes.npz') as data:
                arrays = dict(data)
                assert row['hashes'] == {k: sha256(v.tobytes()).hexdigest() for k, v in arrays.items()}
                panels = [events(arrays, number) for number in range(717201, 717205)]
            parts = split(panels)
            saved = row['levels']
            for label, other in [('blocked', 'lookahead'), ('accepted', 'intact')]:
                total = parts[label]['all']
                delta = saved['cheap']-saved[other] if label == 'blocked' else saved['lookahead']-saved[other]
                assert abs(total['net']/2048-delta) < 1e-5
            assert parts['blocked']['all']['count'] == sum(p['blocked'] for p in row['panels'].values())
            fits[str(seed)] = parts
            samples.extend(panels)
        result[arm] = dict(total=split(samples), fits=fits)
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify the trajectories.')
    print(json.dumps(inspect(*map(Path, sys.argv[1:])), indent=2, allow_nan=False))
