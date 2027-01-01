"""Reconstruct vetoes, physical commands, matched-start costs and per-seed decisions."""
from collections import defaultdict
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


spec = spec_from_file_location('coast', Path(__file__).parents[1]/'coasting/verify.py')
coast = module_from_spec(spec)
spec.loader.exec_module(coast)
EXCHANGES = ['position', 'velocity', 'joint']
METHODS = ['intact', *EXCHANGES]
ARMS = ('constant', 'clock')
PAIRS = [[key, 'intact'] for key in EXCHANGES]+[['position', 'velocity']]
EFFECTS = ['position', 'velocity', 'joint', 'excess_position_loss']
EVENTS = ['added', 'removed', 'retimed', 'unchanged']


def physical_paths(data, weights):
    states = coast.panel(717198)
    np.testing.assert_array_equal(states, data['states'])
    zero = data['zero']
    base = coast.replay(states, zero, weights, 'zero')
    actual = coast.replay(states, data['once'], weights, 'once')
    paths = data['commands']
    assert paths.shape == (10, 1024, 10)
    gains = data['gains']
    assert gains.shape == (512, 10)
    for t, path in enumerate(paths):
        x, v = states.T
        cost = np.zeros(len(x))
        for step, a in enumerate(path.T):
            wait_free, sign = coast.command(weights, x, v, 0.)
            np.testing.assert_array_equal(a, wait_free*sign*(step != t))
            action = a.astype(np.float32)
            v = .9*v+.045*action
            x = x+v
            cost += x*x+.4*(v*v)+.002*(action*action)
        np.testing.assert_array_equal(cost[:512], cost[512:])
        np.testing.assert_allclose(gains[:, t], base-cost[:512], atol=1e-5, rtol=0)
    return states[:512], zero[:512], base-actual


def check_gate(data, weights, states, actions):
    groups = defaultdict(list)
    for i, path in enumerate(actions):
        groups[tuple(path)].append(i)
    sizes = np.array([len(groups[tuple(path)]) for path in actions])
    i = np.repeat(np.arange(len(actions)), sizes)
    j = np.concatenate([groups[tuple(path)] for path in actions])
    times = {key: np.full(len(i), 10) for key in METHODS}
    x, v = states.T
    for step, action in enumerate(actions.T):
        own, _ = coast.command(weights, x, v, -10/19)
        for key in METHODS:
            active = np.flatnonzero((action[i] != 0) & (times[key] == 10))
            if not len(active):
                continue
            a, b = i[active], j[active]
            if key == 'intact':
                fire = own[a]
            elif key == 'joint':
                fire = own[b]
            else:
                sx, sv = (x[b], v[a]) if key == 'position' else (x[a], v[b])
                fire, _ = coast.command(weights, sx, sv, -10/19)
            times[key][active[~fire]] = step
        v = .9*v+.045*action.astype(np.float32)
        x = x+v
    for key in METHODS:
        np.testing.assert_array_equal(times[key], data[key])
    original = times['intact'][i == j]
    np.testing.assert_array_equal(times['joint'], original[j])
    return i, sizes, times


def event_masks(original, altered):
    return dict(added=(original == 10) & (altered < 10),
                removed=(original < 10) & (altered == 10),
                retimed=(original < 10) & (altered < 10) & (original != altered),
                unchanged=original == altered)


def verify_one(model, path):
    raw = json.loads((path/'results.json').read_bytes())['values']
    scores = {(v['metric'], v['case']): v['value'] for v in raw}
    assert len(scores) == len(raw) == len(METHODS)*512
    weights = load_file(model)
    with np.load(path/'episodes.npz') as data:
        states, actions, learned = physical_paths(data, weights)
        i, sizes, times = check_gate(data, weights, states, actions)
        gains = np.column_stack([data['gains'], np.zeros(512)])
        arrays = {k: sha256(data[k].tobytes()).hexdigest() for k in data.files}
    means, details = {}, {}
    offsets = np.cumsum(sizes)-sizes
    for key in METHODS:
        expected = np.add.reduceat(gains[i, times[key]], offsets)/sizes
        values = [scores[key, f'pair-{n}'] for n in range(512)]
        np.testing.assert_allclose(values, expected, rtol=0, atol=1e-12)
        means[key] = math.fsum(values)/512
    np.testing.assert_allclose(learned, gains[np.arange(512), times['intact'][offsets]], rtol=0, atol=1e-5)
    for key in EXCHANGES:
        events = event_masks(times['intact'], times[key])
        difference = gains[i, times['intact']]-gains[i, times[key]]
        contribution = {name: math.fsum(difference[mask]/sizes[i[mask]])/512 for name, mask in events.items()}
        frequency = {name: math.fsum(1/sizes[i[mask]])/512 for name, mask in events.items()}
        assert abs(math.fsum(contribution.values())-(means['intact']-means[key])) < 1e-12
        assert abs(math.fsum(frequency.values())-1) < 1e-12
        if key == 'joint':
            assert abs(frequency['added']-frequency['removed']) < 1e-12
        details[key] = dict(frequency=frequency, loss=contribution)
    return means, details, dict(matches=len(i), alternatives=int((sizes > 1).sum()), arrays=arrays,
                                model=sha256(model.read_bytes()).hexdigest(),
                                scores=sha256(json.dumps(sorted(scores.items())).encode()).hexdigest())


def describe(values):
    omitted = [math.fsum(values[:i]+values[i+1:])/31 for i in range(32)]
    return dict(mean=math.fsum(values)/32, positive=sum(x > 0 for x in values),
                negative=sum(x < 0 for x in values), tied=values.count(0),
                omit_one_seed=[min(omitted), max(omitted)], by_seed=values)


def summarize(levels, details):
    events = {}
    for key in EXCHANGES:
        events[key] = {stat: {event: math.fsum(r[key][stat][event] for r in details)/32 for event in EVENTS}
                       for stat in ('frequency', 'loss')}
    effects = {label: describe([x-y for x, y in zip(levels[b], levels[a], strict=True)])
               for label, (a, b) in zip(EFFECTS, PAIRS, strict=True)}
    return dict(levels={key: math.fsum(values)/32 for key, values in levels.items()},
                effects=effects, events=events)


def decision(effects):
    contrast = effects['excess_position_loss']
    low, high = contrast['omit_one_seed']
    votes = contrast['positive']-contrast['negative']
    if votes > 0 and low > 0 and effects['position']['mean'] > 0:
        return 'position'
    if votes < 0 and high < 0 and effects['velocity']['mean'] > 0:
        return 'velocity'
    return 'unresolved'


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'cues', METHODS, arms=['signal', *ARMS],
                                           limit=1, verify_inputs=True, paired_change='describe', metric_pairs=PAIRS)
    parent = v1.verify_saved_benchmark_inputs(outputs, 'schedule')
    old = {p['subject']: p for p in parent['products'] if p['run_id'] in parent['roots']}
    assert len(old) == len(parent['roots']) == len(report['verified_inputs']['roots']) == 64
    assert {p['commit'] for p in old.values()} == {'a344a8ef86e9c7ff3271f175d4214398a0b5ab82'}
    assert [r['seed'] for r in report['runs']] == list(range(201, 233))
    records, summary = {}, {}
    for arm in ARMS:
        levels = {name: [] for name in METHODS}
        details = []
        for row in report['runs']:
            name = f"timing-{arm}-{row['seed']}"
            run = row['arms'][arm]['run_id']
            assert row['arms'][arm]['subject'] == name
            fit = report['fit_inputs']['by_evaluation'][run]['run_id']
            assert old[name]['inputs']['{recipe}']['run_id'] == fit
            means, events, checks = verify_one(outputs/fit/'model.safetensors', outputs/run)
            records[name] = dict(fit=fit, evaluation=run, parent=old[name]['run_id'], events=events, **checks)
            details.append(events)
            for key in METHODS:
                levels[key].append(means[key])
        for metric, key in zip(report['metrics'], METHODS, strict=True):
            assert metric['metric'] == key
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], levels[key], atol=1e-12, rtol=0)
        summary[arm] = summarize(levels, details)
        rows = [records[row['arms'][arm]['subject']] for row in report['runs']]
        for count in ('matches', 'alternatives'):
            summary[arm][count] = sum(r[count] for r in rows)
    for change, key in zip(report['paired_changes'], EFFECTS, strict=True):
        a, b = [np.array(summary[arm]['effects'][key]['by_seed']) for arm in ARMS]
        np.testing.assert_allclose(change['by_seed'], b-a, atol=1e-12, rtol=0)
    summary['primary'] = decision(summary['clock']['effects'])
    return dict(records=records, summary=summary)


def repeat(first, second):
    reports = [json.loads(p.read_bytes()) for p in (first, second)]
    ids = [row.pop(k) for r in reports for row in r['records'].values() for k in ('parent', 'fit', 'evaluation')]
    assert len(ids) == len(set(ids)) == 384 and reports[0] == reports[1]
    return reports[0]['summary']


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify the study.')
    fn = repeat if sys.argv[1] == '--repeat' else inspect
    print(json.dumps(fn(*map(Path, sys.argv[-2:])), indent=2, allow_nan=False))
