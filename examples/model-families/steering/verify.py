"""Replay decisions independently and exhaust all 59,049 final action sequences."""
import hashlib
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.numpy import load_file

from tuldok_project import v1


def fingerprint(path):
    digest = hashlib.sha256()
    for key, value in sorted(load_file(path).items()):
        digest.update(json.dumps([key, value.shape, value.dtype.str]).encode())
        digest.update(value.tobytes())
    return digest.hexdigest()


def simulate(states, actions):
    x, v = states.astype(float).T
    assert len(actions) == len(x) and np.isin(actions, [-1, 0, 1]).all()
    cost = np.zeros_like(x)
    for a in actions.astype(float).T:
        v = (90*v+4.5*a)/100
        x = x+v
        cost += x**2 + .4*v**2 + .002*a**2
    return np.stack([x, v], axis=1), cost


def tail_minimum(states):
    # For a fixed suffix, its quadratic part is independent of actions.
    # Obtain the constant and linear terms by replaying the whole grid.
    actions = np.array(list(itertools.product([-1, 0, 1], repeat=10)))
    def costs(x, v):
        return simulate(np.tile([x, v], (len(actions), 1)), actions)[1]
    intercept = costs(0, 0)
    dx = (costs(1, 0)-costs(-1, 0))/2
    dv = (costs(0, 1)-costs(0, -1))/2
    fixed = simulate(states, np.zeros((len(states), 10)))[1]
    return fixed + np.array([np.min(intercept+x*dx+v*dv) for x, v in states])


def inspect(root, retained=None):
    rows = []
    for panel, count in [('steering-original', 128), ('steering-repeat', 256)]:
        trace = v1.verify_saved_benchmark_inputs(root, panel)
        items = {r['run_id']: r for r in trace['products']}
        assert len(trace['roots']) == 2
        assert {items[r]['subject'] for r in trace['roots']} == {'control-s17', 'control-s29'}
        previous = None
        for run in trace['roots']:
            score = items[run]
            name = score['subject']
            fit = score['inputs']['{recipe}']['run_id']
            assert items[fit]['reference'] == 'recipes/'+name
            weights = fingerprint(root/fit/'model.safetensors')
            with np.load(root/run/'episodes.npz', allow_pickle=False) as data:
                initial, policy = data['initial'], data['policy']
                assert initial.shape == (count, 2) and policy.shape == (count, 20)
                assert data["suffix"].shape == (count, 10)
                assert data["optimal"].shape == data["rounded"].shape == policy.shape
                if previous is not None:
                    np.testing.assert_array_equal(previous, initial)
                previous = initial
                if retained is not None:
                    assert weights == fingerprint(retained/name/'fit/model.safetensors')
                    if count == 128:
                        with np.load(retained/name/'evaluation/episodes.npz', allow_pickle=False) as pilot:
                            np.testing.assert_array_equal(initial, pilot['initial'])
                            np.testing.assert_array_equal(policy, pilot['cost'])
                mid, spent = simulate(initial, policy[:, :10])
                paid = simulate(mid, policy[:, 10:])[1]
                tail = simulate(mid, data['suffix'])[1]
                np.testing.assert_allclose(tail, tail_minimum(mid), atol=1e-9, rtol=0)
                best = simulate(initial, data['optimal'])[1]
                feedback = simulate(initial, data['rounded'])[1]
            diff = spent+paid-feedback
            first, last = spent+tail-best, paid-tail
            excess = spent+paid-best
            assert min(first.min(), last.min(), (feedback-best).min()) >= -1e-9
            np.testing.assert_allclose(first+last, excess, atol=1e-9, rtol=0)
            metrics = dict(policy=spent+paid, rounded=feedback, optimal=best, difference=diff,
                           early=first, late=last, excess=excess)
            raw = json.loads((root/run/'results.json').read_text())
            values = {(v['case'], v['metric']): v['value'] for v in raw['values']}
            assert len(values) == len(raw['values']) == count*len(metrics)
            for key, series in metrics.items():
                np.testing.assert_allclose(series, [values[f'{panel}-{i}', key] for i in range(count)],
                                           atol=1e-9, rtol=0)
            rows.append(dict(panel=panel, subject=name, weights=weights, count=count, fit=fit, evaluation=run,
                             means={k: float(v.mean()) for k, v in metrics.items()},
                             wins=int((diff < -1e-9).sum()), ties=int((abs(diff) <= 1e-9).sum()),
                             early_share=float(first.sum()/excess.sum()), worst_index=int(excess.argmax()),
                             worst_excess=float(excess.max())))
    assert len({r['fit'] for r in rows}) == 2
    return rows


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    print(json.dumps(inspect(*map(Path, sys.argv[1:])), indent=2))
