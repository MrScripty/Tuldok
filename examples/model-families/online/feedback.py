"""Exploratory cost attribution on an already verified Steering online export."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np


def costs(states, actions):
    x, v = states.T
    rows = []
    for a in actions.astype(np.float32).T:
        v = .9*v+.045*a
        x = x+v
        rows.append(x*x+.4*(v*v)+.002*(a*a))
    return np.stack(rows, axis=1).astype(float)


def parts(data):
    intact, cheap, both, last = [data[k+'_first'] for k in ('intact', 'cheap', 'both', 'last')]
    table = np.pad(data['gains'], ((0, 0), (0, 1)))
    case = np.arange(len(table))
    assert len(case) == 512 and (cheap <= both).all() and (both <= intact).all() and (cheap <= last).all()
    delta = table[case, cheap]-table[case, intact]
    advantage = table[case, cheap]-table[case, both]
    extension = cheap < intact
    step = np.arange(10)[None, :]
    now = (step == cheap[:, None]) & extension[:, None]
    saved = costs(data['states'], data['intact_actions'])-costs(data['states'], data['cheap_actions'])
    np.testing.assert_array_equal(saved[:512], saved[512:])
    saved = saved[:512]
    assert (saved[now] > 0).all() and not saved[step < cheap[:, None]].any()
    immediate = np.where(now, saved, 0).sum(axis=1)
    later = np.where(step > cheap[:, None], saved, 0).sum(axis=1)
    np.testing.assert_allclose(delta, immediate+later, atol=1e-5, rtol=0)
    assert not later[cheap == 9].any()
    masks = dict(early=extension & (cheap < 9), final=extension & (cheap == 9),
                 blocked=(cheap < both) & (both == intact), delayed=(cheap < both) & (both < intact))
    values = dict(intact=delta, both=advantage, last=table[case, cheap]-table[case, last],
                  immediate=immediate, later=later)
    for name, mask in masks.items():
        gap = advantage if name in ('blocked', 'delayed') else delta
        values[name] = np.where(mask, gap, 0)
    np.testing.assert_array_equal(delta, values['early']+values['final'])
    np.testing.assert_array_equal(advantage, values['blocked']+values['delayed'])
    return {k: math.fsum(v)/512 for k, v in values.items()}, {k: int(v.sum()) for k, v in masks.items()}


def inspect(outputs, report, arm):
    rows, counts = [], {}
    for seed in range(201, 233):
        record = report['records'][f'timing-{arm}-{seed}']
        with np.load(outputs/record['evaluation']/'episodes.npz') as data:
            assert record['hashes'] == {k: sha256(data[k].tobytes()).hexdigest() for k in data.files}
            row, events = parts(data)
        for name in ('intact', 'both', 'last'):
            assert abs(row[name]-record['levels']['cheap']+record['levels'][name]) < 1e-12
        rows.append(row)
        for k, n in events.items():
            counts[k] = counts.get(k, 0)+n
    summary = {}
    for key in rows[0]:
        values = [row[key] for row in rows]
        ordered = sorted(values)
        summary[key] = dict(mean=math.fsum(values)/32, positive=sum(v > 0 for v in values),
                            negative=sum(v < 0 for v in values), tied=values.count(0),
                            omit_one_seed=[math.fsum(ordered[:-1])/31, math.fsum(ordered[1:])/31],
                            by_seed=values)
    return dict(counts=counts, cheap_minus=summary)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to check the saved episodes.')
    outputs, path = map(Path, sys.argv[1:])
    report = json.loads(path.read_bytes())
    print(json.dumps({arm: inspect(outputs, report, arm) for arm in ('clock', 'constant')},
                     indent=2, allow_nan=False))
