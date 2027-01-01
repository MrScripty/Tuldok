"""Replay all counterfactual actions and check each panel before pooling anything."""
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
METHODS = ['lottery', 'selected', 'learned']
PAIRS = [['lottery', 'learned'], ['lottery', 'selected'], ['selected', 'learned']]
PANELS = {'fresh': 717196, 'old': 717195}
ARMS = ('constant', 'clock')


def play(states, weights, saved, when=None):
    """Recompute every command from current state, overriding only one step."""
    assert saved.shape == (1024, 10)
    x, v = states.T
    first = np.full(len(x), 10)
    total = np.zeros(len(x), dtype=float)
    for step, recorded in enumerate(saved.T):
        active, direction = coast.command(weights, x, v, 0.)
        action = active*direction
        if when is None:
            thrust, _ = coast.command(weights, x, v, -10/19)
            first[(first == 10) & (action != 0) & ~thrust] = step
        else:
            action = np.where(when == step, 0, action)
        np.testing.assert_array_equal(recorded, action)
        a = action.astype(np.float32)
        v = .9*v+.045*a
        x = x+v
        total += x*x+.4*(v*v)+.002*(a*a)
    np.testing.assert_array_equal(total[:512], total[512:])
    np.testing.assert_array_equal(first[:512], first[512:])
    return total[:512], first


def expected(actions, first, savings):
    eligible = [i for i, row in enumerate(actions) if any(row)]
    chosen = [i for i, t in enumerate(first) if t != actions.shape[1]]
    assert set(chosen) <= set(eligible)
    result = {k: np.zeros(len(actions)) for k in METHODS}
    for i in eligible:
        steps = np.flatnonzero(actions[i])
        average = math.fsum(savings[i, steps])/len(steps)
        result['lottery'][i] = average*len(chosen)/len(eligible)
        if i in chosen:
            assert first[i] in steps
            result['selected'][i] = average
            result['learned'][i] = savings[i, first[i]]
    return result, dict(eligible=len(eligible), chosen=len(chosen))


def scores(directory):
    rows = json.loads((directory/'results.json').read_bytes())['values']
    result = {(v['metric'], v['case']): v['value'] for v in rows}
    assert len(rows) == len(result) and all(map(math.isfinite, result.values()))
    return result


def verify_panel(data, label, weights, saved):
    states = coast.panel(PANELS[label])
    np.testing.assert_array_equal(data[label+'_states'], states)
    zero = data[label+'_zero']
    base, when = play(states, weights, zero)
    learned, _ = play(states, weights, data[label+'_once'], when)
    branches = data[label+'_commands']
    assert branches.shape == (10, 1024, 10)
    costs = np.stack([play(states, weights, path, t)[0] for t, path in enumerate(branches)], axis=1)
    gains = data[label+'_gains']
    np.testing.assert_allclose(gains, base[:, None]-costs, atol=1e-5, rtol=0)
    estimates, counts = expected(zero[:512], when[:512], gains)
    np.testing.assert_allclose(estimates['learned'], base-learned, atol=1e-5, rtol=0)
    levels = {}
    for name in METHODS:
        values = [saved[name, f'{label}-{i}'] for i in range(512)]
        np.testing.assert_allclose(values, estimates[name], atol=1e-12, rtol=0)
        levels[name] = math.fsum(values)/512
    return dict(**levels, **counts)


def check_parent(previous, current, data, arm):
    prefix = 'cc_' if arm == 'constant' else 'kk_'
    before = scores(previous)
    with np.load(previous/'episodes.npz') as prior:
        np.testing.assert_array_equal(prior[prefix+'deliver'], data['old_zero'])
        np.testing.assert_array_equal(prior[prefix+'omit'], data['old_once'])
    for i in range(512):
        case = f'pair-{i}'
        assert before[prefix+'deliver', case]-before[prefix+'omit', case] == current['learned', f'old-{i}']


def describe(values):
    without = [math.fsum(values[:i]+values[i+1:])/(len(values)-1) for i in range(len(values))]
    return dict(mean=math.fsum(values)/len(values), positive=sum(v > 0 for v in values),
                negative=sum(v < 0 for v in values), tied=values.count(0),
                omit_one_seed=[min(without), max(without)], by_seed=values)


def summarize(rows):
    result = {}
    for arm in ARMS:
        levels = {k: [r[arm][k] for r in rows] for k in METHODS}
        effects = {key: describe([x-y for x, y in zip(levels[b], levels[a], strict=True)])
                   for key, (a, b) in zip(('advantage', 'starts', 'timing'), PAIRS, strict=True)}
        assert abs(effects['advantage']['mean']-effects['starts']['mean']-effects['timing']['mean']) < 1e-12
        result[arm] = dict(**effects, levels={k: math.fsum(v)/len(rows) for k, v in levels.items()},
                           eligible=sum(r[arm]['eligible'] for r in rows), chosen=sum(r[arm]['chosen'] for r in rows))
    result['difference'] = describe([k-c for k, c in zip(result['clock']['advantage']['by_seed'],
                                                        result['constant']['advantage']['by_seed'], strict=True)])
    return result


def passes(effect):
    return effect['mean'] > 0 and effect['positive'] > effect['negative'] and effect['omit_one_seed'][0] > 0


def compare_pooled(report, summaries, panel_rows):
    for metric, key in zip(report['metrics'], METHODS, strict=True):
        assert metric['metric'] == key
        for arm in ARMS:
            pooled = [sum(pair[p][arm][key] for p in PANELS)/2 for pair in panel_rows]
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], pooled, atol=1e-12, rtol=0)
    for change, key in zip(report['paired_changes'], ('advantage', 'starts', 'timing'), strict=True):
        paired = [np.array(s[arm][key]['by_seed']) for s in summaries.values() for arm in ARMS]
        np.testing.assert_allclose(change['by_seed'], (paired[1]-paired[0]+paired[3]-paired[2])/2,
                                   atol=1e-12, rtol=0)


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'lottery', METHODS, arms=['signal', *ARMS],
                                           limit=1, verify_inputs=True, paired_change='describe', metric_pairs=PAIRS)
    parent = v1.verify_saved_benchmark_inputs(outputs, 'veto')
    old = {r['subject']: r for r in parent['products'] if r['run_id'] in parent['roots']}
    assert len(old) == len(parent['roots']) == len(report['verified_inputs']['roots']) == 64
    assert {r['commit'] for r in old.values()} == {'f04c21d4bfdec819c3d55118766b903dd12d32e6'}
    assert [r['seed'] for r in report['runs']] == list(range(201, 233))
    records, panel_rows = {}, []
    for row in report['runs']:
        pair = {k: {} for k in PANELS}
        for arm in ARMS:
            name = f"timing-{arm}-{row['seed']}"
            assert row['arms'][arm]['subject'] == name
            run = row['arms'][arm]['run_id']
            fit = report['fit_inputs']['by_evaluation'][run]['run_id']
            assert old[name]['inputs']['{recipe}']['run_id'] == fit
            model = outputs/fit/'model.safetensors'
            weights = load_file(model)
            previous = old[name]['run_id']
            saved = scores(outputs/run)
            assert len(saved) == 1024*len(METHODS)
            with np.load(outputs/run/'episodes.npz') as data:
                for label in PANELS:
                    pair[label][arm] = verify_panel(data, label, weights, saved)
                check_parent(outputs/previous, saved, data, arm)
                arrays = {k: sha256(data[k].tobytes()).hexdigest() for k in data.files}
            records[name] = dict(fit=fit, evaluation=run, parent=previous, arrays=arrays,
                                 model=sha256(model.read_bytes()).hexdigest(),
                                 scores=sha256(json.dumps(sorted(saved.items())).encode()).hexdigest())
        panel_rows.append(pair)
    summaries = {p: summarize([r[p] for r in panel_rows]) for p in PANELS}
    compare_pooled(report, summaries, panel_rows)
    return dict(records=records, panels=summaries, primary_passed=passes(summaries['fresh']['clock']['advantage']))


def repeat(first, second):
    reports = [json.loads(p.read_bytes()) for p in (first, second)]
    ids = [row.pop(k) for r in reports for row in r['records'].values() for k in ('parent', 'fit', 'evaluation')]
    assert len(set(ids)) == len(ids) == 384 and reports[0] == reports[1]
    return {k: v for k, v in reports[0].items() if k != 'records'}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify the study.')
    fn = repeat if sys.argv[1] == '--repeat' else inspect
    print(json.dumps(fn(*map(Path, sys.argv[-2:])), indent=2, allow_nan=False))
