"""Reconstruct both kinds of perturbation directly from each saved fit."""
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

spec = spec_from_file_location('lottery', Path(__file__).parents[1]/'lottery/verify.py')
lottery = module_from_spec(spec)
spec.loader.exec_module(lottery)
coast = lottery.coast
ARMS = ('constant', 'clock')
PROBES = ['equal_x', 'equal_v', 'local_x', 'local_v']
METHODS = ['intact', *PROBES]
PAIRS = [[k, 'intact'] for k in PROBES]+[['equal_x', 'equal_v'], ['local_x', 'local_v']]
EFFECTS = PROBES+['equal_gap', 'local_gap']
RADII = (.25, .5, 1.)


def replay_gate(states, weights, actions):
    # Derive the distances in network coordinates for each history.
    groups = defaultdict(list)
    for i, path in enumerate(actions):
        groups[tuple(path)].append(i)
    first = np.full((3, 4, 2, 512), 10)
    x, v = states.T
    for t, action in enumerate(actions.T):
        sx, sv = np.zeros((2, len(x)))
        for ids in groups.values():
            sx[ids] = np.std(x[ids], dtype=float)
            sv[ids] = np.std(5*v[ids].astype(float))
        common = np.sqrt(sx*sv)
        for j, width in enumerate((common, common, sx, sv)):
            for i, radius in enumerate(RADII):
                for k, sign in enumerate((-1, 1)):
                    move = sign*radius*width
                    a = x if j % 2 else (x+move).astype(np.float32)
                    b = (v+move/5).astype(np.float32) if j % 2 else v
                    active, _ = coast.command(weights, a, b, -10/19)
                    steps = first[i, j, k]
                    steps[(steps == 10) & ~active & (action != 0)] = t
        v = .9*v+.045*action.astype(np.float32)
        x = x+v
    return first


def explain(original, times, loss):
    """Exploratory contributions, always retaining the full denominator."""
    changed = times != original
    masks = dict(added=changed & (original == 10), removed=changed & (times == 10),
                 retimed=changed & (times < 10) & (original < 10))
    np.testing.assert_array_equal(sum(masks.values()), changed)
    assert not np.any(loss[~changed])
    return {key: dict(count=int(mask.sum()), loss=math.fsum(loss[mask])/loss.size)
            for key, mask in masks.items()}


def verify_one(model, path):
    weights = load_file(model)
    states = coast.panel(717199)
    with np.load(path/'episodes.npz') as data:
        np.testing.assert_array_equal(data['states'], states)
        base, original = lottery.play(states, weights, data['zero'])
        actual, _ = lottery.play(states, weights, data['once'], original)
        gains = data['gains']
        assert data['commands'].shape == (10, 1024, 10) and gains.shape == (512, 10)
        for t, recorded in enumerate(data['commands']):
            cost, _ = lottery.play(states, weights, recorded, t)
            np.testing.assert_allclose(gains[:, t], base-cost, atol=1e-5, rtol=0)
        times = replay_gate(states[:512], weights, data['zero'][:512])
        np.testing.assert_array_equal(times, data['times'])
        hashes = {k: sha256(data[k].tobytes()).hexdigest() for k in data.files}
    table = np.column_stack([gains, np.zeros(512)])
    original = original[:512]
    intact = table[np.arange(512), original]
    np.testing.assert_allclose(base-actual, intact, atol=1e-5, rtol=0)
    probe = table[np.arange(512), times]
    rows = lottery.scores(path)
    assert len(rows) == len(METHODS)*512
    for name, expected in zip(METHODS, [intact, *probe[1].mean(axis=1)], strict=True):
        values = [rows[name, f'pair-{i}'] for i in range(512)]
        np.testing.assert_allclose(expected, values, atol=1e-12, rtol=0)
    levels = [dict(intact=math.fsum(intact)/512,
                   **{k: math.fsum(v.flat)/1024 for k, v in zip(PROBES, panel, strict=True)})
              for panel in probe]
    events = {name: explain(original, times[1, j], intact-probe[1, j]) for j, name in enumerate(PROBES)}
    return dict(levels=levels, events=events, changed=(times != original).sum(axis=(2, 3)).tolist(), hashes=hashes)


def decide(effects, convention):
    gap = effects[convention+'_gap']
    lo, hi = gap['omit_one_seed']
    votes = gap['positive']-gap['negative']
    if lo > 0 and votes > 0 and effects[convention+'_x']['mean'] > 0:
        return 'position'
    if hi < 0 and votes < 0 and effects[convention+'_v']['mean'] > 0:
        return 'velocity'
    return 'unresolved'


def summarize(rows, radius):
    idx = RADII.index(radius)
    levels = {k: [row['levels'][idx][k] for row in rows] for k in METHODS}
    effects = {key: lottery.describe([b-a for a, b in zip(levels[x], levels[y], strict=True)])
               for key, (x, y) in zip(EFFECTS, PAIRS, strict=True)}
    return dict(radius=radius, intact=math.fsum(levels['intact'])/32, effects=effects,
                changed={k: sum(row['changed'][idx][j] for row in rows) for j, k in enumerate(PROBES)},
                decision={k: decide(effects, k) for k in ('equal', 'local')})


def contributions(rows, primary):
    result = {}
    for name in PROBES:
        events = {}
        for event in ('added', 'removed', 'retimed'):
            values = [row['events'][name][event] for row in rows]
            events[event] = dict(count=sum(v['count'] for v in values),
                                 loss=math.fsum(v['loss'] for v in values)/32)
        assert sum(v['count'] for v in events.values()) == primary['changed'][name]
        assert abs(math.fsum(v['loss'] for v in events.values())-primary['effects'][name]['mean']) < 1e-12
        result[name] = events
    return result


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'scale', METHODS, arms=['signal', *ARMS],
                                           limit=1, verify_inputs=True, paired_change='describe', metric_pairs=PAIRS)
    parent = v1.verify_saved_benchmark_inputs(outputs, 'cues')
    old = {p['subject']: p for p in parent['products'] if p['run_id'] in parent['roots']}
    assert len(old) == len(parent['roots']) == len(report['verified_inputs']['roots']) == 64
    assert {p['commit'] for p in old.values()} == {'26d73476674fd6f92fad681377cc8be7d8c66782'}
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
            expected = [r['levels'][1][key] for r in rows]
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], expected, atol=1e-12, rtol=0)
        summary[arm] = [summarize(rows, r) for r in RADII]
        summary[arm][1]['events'] = contributions(rows, summary[arm][1])
    for change, key in zip(report['paired_changes'], EFFECTS, strict=True):
        a, b = [np.array(summary[arm][1]['effects'][key]['by_seed']) for arm in ARMS]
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
