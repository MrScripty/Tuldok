"""Reconstruct opportunities before the first veto, then verify complete physical rollouts."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1

spec = spec_from_file_location('lottery', Path(__file__).parents[1]/'lottery/verify.py')
lottery = module_from_spec(spec)
spec.loader.exec_module(lottery)
coast = lottery.coast
ARMS = ('constant', 'clock')
METHODS = ['intact', 'near', 'cheap', 'both', 'last', 'random']
PAIRS = [[name, 'both'] for name in ('intact', 'random', 'near', 'cheap', 'last')]


def times(states, zero, weights, intact):
    # All rules see exactly the original histories up to their first omission.
    x, v = states.T
    steps = {name: intact.copy() for name in METHODS[:-1]}
    for t, action in enumerate(zero.T):
        left, _ = coast.command(weights, x-.01, v, -10/19)
        right, _ = coast.command(weights, x+.01, v, -10/19)
        close = ~(left & right)
        a = action.astype(np.float32)
        slow = .9*v
        v = slow+.045*a
        coasting = (x+slow)**2+.4*slow**2
        x = x+v
        cheaper = coasting < x**2+.4*v**2+.002*a**2
        for name, mask in [('near', close), ('cheap', cheaper), ('both', close & cheaper),
                           ('last', cheaper & (t == 9))]:
            where = (action != 0) & mask & (steps[name] > t)
            steps[name][where] = t
    return steps


def expected_random(zero, original, both, gains, p):
    assert math.isfinite(p) and 0 <= p <= 1
    changes, scores = [], []
    for row, end, table in zip(zero, original, gains, strict=True):
        remaining = 1.
        pieces = []
        for step, action in enumerate(row[:end]):
            if action:
                pieces.append(remaining*p*table[step])
                remaining *= 1-p
        changes.append(1-remaining)
        if end < len(row):
            pieces.append(remaining*table[end])
        scores.append(math.fsum(pieces))
    assert abs(math.fsum(changes)-np.count_nonzero(both < original)) <= 1e-9
    return np.array(scores)


def events(original, new, delta):
    assert (new <= original).all()
    assert not np.any(delta[new == original])
    result = {}
    for kind, mask in [('added', (new < original) & (original == 10)),
                       ('earlier', (new < original) & (original < 10))]:
        values = delta[mask]
        result[kind] = dict(benefit=int(sum(values > 0)), harm=int(sum(values < 0)), tie=int(sum(values == 0)),
                            contribution=math.fsum(values)/len(delta))
    return result


def verify_one(model, path):
    weights = load_file(model)
    states = coast.panel(717200)
    with np.load(path/'episodes.npz') as data:
        np.testing.assert_array_equal(data['states'], states)
        zero = data['zero']
        base, original = lottery.play(states, weights, zero)
        chosen = times(states, zero, weights, original)
        gains = data['gains']
        assert data['commands'].shape == (10, 1024, 10) and gains.shape == (512, 10)
        for t, recorded in enumerate(data['commands']):
            cost, _ = lottery.play(states, weights, recorded, t)
            np.testing.assert_allclose(gains[:, t], base-cost, atol=1e-5, rtol=0)
        table = np.pad(gains, ((0, 0), (0, 1)))
        scores = {}
        np.testing.assert_array_equal(data['once'], data['intact_actions'])
        for name, first in chosen.items():
            np.testing.assert_array_equal(first[512:], first[:512])
            np.testing.assert_array_equal(first[:512], data[name+'_first'])
            cost, _ = lottery.play(states, weights, data[name+'_actions'], first)
            scores[name] = table[np.arange(512), first[:512]]
            np.testing.assert_allclose(scores[name], base-cost, atol=1e-5, rtol=0)
        p = float(data['rate'])
        scores['random'] = expected_random(zero[:512], original[:512], chosen['both'][:512], gains, p)
        hashes = {key: sha256(data[key].tobytes()).hexdigest() for key in data.files}
    rows = lottery.scores(path)
    assert len(rows) == len(METHODS)*512
    for name, expected in scores.items():
        values = [rows[name, f'pair-{i}'] for i in range(512)]
        np.testing.assert_allclose(values, expected, atol=1e-12, rtol=0)
    effects = {k: events(original[:512], chosen[k][:512], scores[k]-scores['intact'])
               for k in ('near', 'cheap', 'both', 'last')}
    return dict(levels={k: math.fsum(values)/512 for k, values in scores.items()}, rate=p,
                events=effects, hashes=hashes)


def summarize(records):
    assert len(records) == 32
    levels = {k: [r['levels'][k] for r in records] for k in METHODS}
    effects = {before: lottery.describe([a-b for a, b in zip(levels[after], levels[before], strict=True)])
               for before, after in PAIRS}
    breakdown = {}
    for name in ('near', 'cheap', 'both', 'last'):
        breakdown[name] = {}
        for event in ('added', 'earlier'):
            rows = [r['events'][name][event] for r in records]
            breakdown[name][event] = dict(**{k: sum(row[k] for row in rows) for k in ('benefit', 'harm', 'tie')},
                                          contribution=lottery.describe([row['contribution'] for row in rows]))
        for i, (before, after) in enumerate(zip(levels['intact'], levels[name], strict=True)):
            total = math.fsum(row['contribution']['by_seed'][i] for row in breakdown[name].values())
            assert abs(after-before-total) <= 1e-12
    passes = all(lottery.passes(effects[k]) for k in ('intact', 'random'))
    added = breakdown['both']['added']['contribution']['mean']
    return dict(levels={k: math.fsum(v)/32 for k, v in levels.items()}, both_minus=effects,
                events=breakdown, improves=passes, new_starts_contribute=passes and added > 0)


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'online', METHODS, arms=['signal', *ARMS],
                                           limit=1, verify_inputs=True, paired_change='describe', metric_pairs=PAIRS)
    parent = v1.verify_saved_benchmark_inputs(outputs, 'scale')
    old = {p['subject']: p for p in parent['products'] if p['run_id'] in parent['roots']}
    assert len(old) == len(parent['roots']) == len(report['verified_inputs']['roots']) == 64
    assert {p['commit'] for p in old.values()} == {'50ff5ee3d7b15e078af5d88f552d6623f7dac319'}
    assert [r['seed'] for r in report['runs']] == list(range(201, 233))
    records, summary = {}, {}
    for arm in ARMS:
        rows = []
        for row in report['runs']:
            name = f"timing-{arm}-{row['seed']}"
            run = row['arms'][arm]['run_id']
            assert row['arms'][arm]['subject'] == name
            fit = report['fit_inputs']['by_evaluation'][run]['run_id']
            assert old[name]['inputs']['{recipe}']['run_id'] == fit
            checks = verify_one(outputs/fit/'model.safetensors', outputs/run)
            records[name] = dict(fit=fit, evaluation=run, parent=old[name]['run_id'], **checks)
            rows.append(checks)
        for metric, key in zip(report['metrics'], METHODS, strict=True):
            assert metric['metric'] == key
            expected = [r['levels'][key] for r in rows]
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], expected, atol=1e-12, rtol=0)
        summary[arm] = summarize(rows)
    for change, (key, _) in zip(report['paired_changes'], PAIRS, strict=True):
        a, b = [np.array(summary[arm]['both_minus'][key]['by_seed']) for arm in ARMS]
        np.testing.assert_allclose(change['by_seed'], b-a, atol=1e-12, rtol=0)
    return dict(records=records, summary=summary)


def repeat(first, second):
    reports = [json.loads(p.read_bytes()) for p in (first, second)]
    ids = [r.pop(k) for doc in reports for r in doc['records'].values() for k in ('parent', 'fit', 'evaluation')]
    assert len(set(ids)) == len(ids) == 384 and reports[0] == reports[1]
    return reports[0]['summary']


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify the study.')
    fn = repeat if sys.argv[1] == '--repeat' else inspect
    print(json.dumps(fn(*map(Path, sys.argv[-2:])), indent=2, allow_nan=False))
