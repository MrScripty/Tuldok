"""Independently replay steering trajectories and check paired summaries in two exports."""
from collections import Counter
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
METHODS = ['first', 'last', 'best', 'permuted', 'uniform', 'learned']
ARMS = ('constant', 'clock')
PAIRS = [[method, 'learned'] for method in METHODS[:-1]]


def check_paths(data, weights):
    states = coast.panel(717197)
    np.testing.assert_array_equal(data['states'], states)
    zero, once = data['zero'], data['once']
    original = coast.replay(states, zero, weights, 'zero')
    learned = coast.replay(states, once, weights, 'once')
    commands = data['commands']
    assert commands.shape == (10, 1024, 10)
    costs = []
    for when, actions in enumerate(commands):
        x, v = states.T
        total = np.zeros(len(x))
        for t, action in enumerate(actions.T):
            active, direction = coast.command(weights, x, v, 0.)
            np.testing.assert_array_equal(action, active*direction*(t != when))
            a = action.astype(np.float32)
            v = .9*v+.045*a
            x = x+v
            total += x*x+.4*(v*v)+.002*(a*a)
        np.testing.assert_array_equal(total[:512], total[512:])
        costs.append(total[:512])
    gains = data['gains']
    assert gains.shape == (512, 10)
    np.testing.assert_allclose(gains, original[:, None]-np.stack(costs, axis=1), atol=1e-5, rtol=0)
    times = {}
    for i in range(512):
        changes = np.flatnonzero(once[i] != zero[i])
        if len(changes):
            t = int(changes[0])
            assert zero[i, t] and once[i, t] == 0
            np.testing.assert_array_equal(once[i], commands[t, i])
            times[i] = t
    rows, details = controls(gains, zero, times)
    np.testing.assert_allclose(original-learned, rows['learned'], atol=1e-5, rtol=0)
    details['signed'] = signed_history(gains, zero, times)
    return rows, details


def controls(gains, zero, times):
    available = {i: tuple(np.flatnonzero(zero[i])) for i in times}
    counts = Counter((available[i], t) for i, t in times.items())
    schedules = np.zeros((10, 512))
    rows = {key: np.zeros(512) for key in METHODS}
    movable = 0
    for i, mask in available.items():
        weights = [counts[mask, t] for t in mask]
        movable += sum(n > 0 for n in weights) > 1
        rows['permuted'][i] = math.fsum(n*gains[i, j] for n, j in zip(weights, mask))/sum(weights)
        rows['uniform'][i] = math.fsum(gains[i, j] for j in mask)/len(mask)
        rows['learned'][i] = gains[i, times[i]]
        for target in range(10):
            nearest = min(mask, key=lambda j: (abs(j-target), j))
            schedules[target, i] = gains[i, nearest]
    totals = [math.fsum(values)/512 for values in schedules]
    winner = totals.index(max(totals))
    rows.update(first=schedules[0], last=schedules[9], best=schedules[winner])
    return rows, dict(chosen=len(times), movable=movable, target=winner, fixed_means=totals)


def signed_history(gains, zero, times):
    """Exploratory check after inspection. Match direction as well as thrust availability."""
    groups = {}
    for i in times:
        groups.setdefault(tuple(zero[i]), []).append(i)
    movable, effects = 0, []
    for members in groups.values():
        steps = [times[i] for i in members]
        if len(set(steps)) == 1:
            continue
        movable += len(members)
        for i in members:
            effects.append(gains[i, times[i]] - math.fsum(gains[i, steps])/len(steps))
    return dict(movable=movable, mean=math.fsum(effects)/512)


def describe(values):
    omitted = [math.fsum(values[:i]+values[i+1:])/31 for i in range(32)]
    return dict(mean=math.fsum(values)/32, positive=sum(x > 0 for x in values),
                negative=sum(x < 0 for x in values), tied=values.count(0),
                omit_one_seed=[min(omitted), max(omitted)], by_seed=values)


def check_one(path, model):
    raw = json.loads((path/'results.json').read_bytes())['values']
    saved = {(r['metric'], r['case']): r['value'] for r in raw}
    assert len(raw) == len(saved) == 512*len(METHODS)
    with np.load(path/'episodes.npz') as data:
        expected, details = check_paths(data, load_file(model))
        arrays = {k: sha256(data[k].tobytes()).hexdigest() for k in data.files}
    levels = {}
    for name, rows in expected.items():
        values = [saved[name, f'pair-{i}'] for i in range(512)]
        np.testing.assert_allclose(rows, values, atol=1e-12, rtol=0)
        levels[name] = math.fsum(values)/512
    return levels, details, dict(arrays=arrays, model=sha256(model.read_bytes()).hexdigest(),
                                 scores=sha256(json.dumps(sorted(saved.items())).encode()).hexdigest())


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'schedule', METHODS, arms=['signal', *ARMS],
                                           limit=1, verify_inputs=True, paired_change='describe', metric_pairs=PAIRS)
    parent = v1.verify_saved_benchmark_inputs(outputs, 'lottery')
    old = {p['subject']: p for p in parent['products'] if p['run_id'] in parent['roots']}
    assert len(old) == len(parent['roots']) == len(report['verified_inputs']['roots']) == 64
    assert {p['commit'] for p in old.values()} == {'003ccdf9613b35c5c93e054414dcc1715ce37a42'}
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
            means, counts, digests = check_one(outputs/run, outputs/fit/'model.safetensors')
            records[name] = dict(fit=fit, evaluation=run, parent=old[name]['run_id'], **digests)
            details.append(counts)
            for key in METHODS:
                levels[key].append(means[key])
        for metric, key in zip(report['metrics'], METHODS, strict=True):
            assert metric['metric'] == key
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], levels[key], atol=1e-12, rtol=0)
        effects = {a: describe([x-y for x, y in zip(levels[b], levels[a], strict=True)]) for a, b in PAIRS}
        summary[arm] = dict(contrasts=effects, levels={k: math.fsum(v)/32 for k, v in levels.items()},
                            chosen=sum(d['chosen'] for d in details), movable=sum(d['movable'] for d in details),
                            signed=dict(movable=sum(d['signed']['movable'] for d in details),
                                        effect=describe([d['signed']['mean'] for d in details])),
                            schedules=details)
    for change, (key, _) in zip(report['paired_changes'], PAIRS, strict=True):
        a, b = [np.array(summary[arm]['contrasts'][key]['by_seed']) for arm in ARMS]
        np.testing.assert_allclose(change['by_seed'], b-a, atol=1e-12, rtol=0)
    for key in ('best', 'permuted'):
        effect = summary['clock']['contrasts'][key]
        effect['passed'] = (effect['mean'] > 0 and effect['positive'] > effect['negative']
                            and effect['omit_one_seed'][0] > 0)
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
