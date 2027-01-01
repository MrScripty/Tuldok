"""Reconstruct all three roles from the original policies, then attribute the gap."""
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
ARMS = {'c': 'constant', 'k': 'clock'}
PAIRS = [[h+g+'_'+a for a in ('deliver', 'omit')] for h in ARMS for g in ARMS]
METRICS = [m for pair in PAIRS for m in pair]


def advance(x, v, action):
    v = .9*v + .045*action.astype(np.float32)
    return x+v, v


def trace(states, history, gate):
    x, v = states.T
    first = np.full(len(x), 10)
    actions = []
    for t in range(10):
        active, direction = coast.command(history, x, v, 0.)
        proposal = active*direction
        late, _ = coast.command(gate, x, v, -10/19)
        first[(first == 10) & (proposal != 0) & ~late] = t
        actions.append(proposal)
        x, v = advance(x, v, proposal)
    return np.stack(actions, axis=1), first


def replay(states, planned, first, responder, omit, saved):
    assert saved.shape == (1024, 10)
    x, v = states.T
    cost = np.zeros(len(x), dtype=float)
    for step, original in enumerate(planned.T):
        active, direction = coast.command(responder, x, v, 0.)
        action = np.where(first < step, active*direction, original)
        if omit:
            action[first == step] = 0
        np.testing.assert_array_equal(saved[:, step], action)
        x, v = advance(x, v, action)
        cost += x*x + .4*(v*v) + .002*(action*action)
    np.testing.assert_array_equal(cost[:512], cost[512:])
    return cost[:512]


def regions(c, k):
    return dict(neither=(c == 10) & (k == 10), same=(c == k) & (c < 10),
                clock_only=(c == 10) & (k < 10), constant_only=(c < 10) & (k == 10),
                clock_earlier=(k < c) & (c < 10), clock_later=(c < k) & (k < 10))


def describe(values):
    without = [math.fsum(values[:i]+values[i+1:])/(len(values)-1) for i in range(len(values))]
    return dict(mean=math.fsum(values)/len(values), positive=sum(x > 0 for x in values),
                negative=sum(x < 0 for x in values), tied=values.count(0),
                omit_one_seed=[min(without), max(without)], by_seed=values)


def decompose(s):
    # First split the difference between sources at each fixed responder.
    history = math.fsum(s['k'+g+r]-s['c'+g+r] for g in ARMS for r in ARMS)/4
    veto = math.fsum(s[h+'k'+r]-s[h+'c'+r] for h in ARMS for r in ARMS)/4
    response = ((s['cck']-s['ccc'])+(s['kkk']-s['kkc']))/2
    gap = s['kkk']-s['ccc']
    assert abs(history+veto+response-gap) < 1e-12
    return dict(history=history, veto=veto, response=response, gap=gap)


def summarize(cells, first):
    savings = {k: [math.fsum(row)/len(row) for row in a] for k, a in cells.items()}
    parts = [decompose({k: v[i] for k, v in savings.items()}) for i in range(len(savings['ccc']))]
    effects = {k: describe([row[k] for row in parts]) for k in parts[0]}
    contrasts = {}
    for h in ARMS:
        groups = regions(first[h+'c'], first[h+'k'])
        assert (sum(groups.values(), start=np.zeros_like(first[h+'c'], dtype=int)) == 1).all()
        for r in ARMS:
            delta = cells[h+'k'+r]-cells[h+'c'+r]
            assert not delta[groups['same'] | groups['neither']].any()
            result = describe([math.fsum(row)/len(row) for row in delta])
            by_group = {key: dict(count=int(mask.sum()), contribution=math.fsum(delta[mask])/delta.size)
                        for key, mask in groups.items()}
            assert abs(math.fsum(v['contribution'] for v in by_group.values())-result['mean']) < 1e-12
            contrasts[h+r] = dict(**result, groups=by_group)
    return dict(cells={k: describe(v) for k, v in savings.items()}, effects=effects, contrasts=contrasts,
                transfers=all(v['mean'] > 0 for v in contrasts.values()))


def scores(directory):
    rows = json.loads((directory/'results.json').read_bytes())['values']
    result = {(row['metric'], row['case']): row['value'] for row in rows}
    assert len(rows) == len(result) and all(map(math.isfinite, result.values()))
    return result


def series(values, key):
    return [values[key, f'pair-{i}'] for i in range(512)]


def check_subject(outputs, old, states, trace_data, weights, arm, index, report):
    row = report['runs'][index]
    label = ARMS[arm]
    subject = f"timing-{label}-{row['seed']}"
    assert row['arms'][label]['subject'] == subject
    run = row['arms'][label]['run_id']
    fit = report['fit_inputs']['by_evaluation'][run]['run_id']
    assert fit == old[subject]['inputs']['{recipe}']['run_id']
    parent = old[subject]['run_id']
    prior = scores(outputs/parent)
    values = scores(outputs/run)
    assert len(values) == 512*len(METRICS)
    cells = {}
    with np.load(outputs/run/'episodes.npz') as data, np.load(outputs/parent/'episodes.npz') as original:
        np.testing.assert_array_equal(data['states'], states)
        for hg, (actions, first) in trace_data.items():
            costs = []
            for name in ('deliver', 'omit'):
                key = hg+'_'+name
                commands = data[key]
                expected = replay(states, actions, first, weights[arm], name == 'omit', commands)
                saved = series(values, key)
                np.testing.assert_allclose(saved, expected, rtol=0, atol=1e-5)
                if hg[0] == hg[1]:
                    prior_key = ARMS[hg[0]]+'_'+name
                    np.testing.assert_array_equal(commands, original[prior_key])
                    assert saved == series(prior, prior_key)
                level = report['metrics'][METRICS.index(key)]['levels'][label]['by_seed'][index]
                assert abs(math.fsum(saved)/512-level) <= 1e-12
                costs.append(np.array(saved))
            cells[hg+arm] = costs[0]-costs[1]
        arrays = {k: sha256(data[k].tobytes()).hexdigest() for k in data.files}
    record = dict(fit=fit, evaluation=run, parent=parent, arrays=arrays,
                  model=sha256((outputs/fit/'model.safetensors').read_bytes()).hexdigest(),
                  scores=sha256(json.dumps(sorted(values.items())).encode()).hexdigest())
    return subject, record, cells


def inspect(project, outputs):
    torch.set_num_threads(1)
    # Each four-metric history has 131,072 readings. Keep both members of each
    # pair together and verify the same inventory and run roster on both reads.
    pin = sha256((outputs/'products.json').read_bytes()).hexdigest()
    batches = [v1.compare_saved_seed_metrics(
        project, outputs, 'veto', METRICS[i:i+4], arms=['signal', *ARMS.values()],
        limit=1, verify_inputs=True, expect_inventory=pin,
        paired_change='describe', metric_pairs=PAIRS[i//2:i//2+2]) for i in (0, 4)]
    for key in ('runs', 'verified_inputs', 'fit_inputs', 'definition_sha256'):
        assert batches[0][key] == batches[1][key]
    report = dict(batches[0])
    for key in ('metrics', 'paired_changes'):
        report[key] = batches[0][key]+batches[1][key]
    parent = v1.verify_saved_benchmark_inputs(outputs, 'swap')
    old = {r['subject']: r for r in parent['products'] if r['run_id'] in parent['roots']}
    assert len(old) == len(parent['roots']) == len(report['verified_inputs']['roots']) == 64
    assert [r['seed'] for r in report['runs']] == list(range(201, 233))
    vetoes = json.loads((project.parent/'code/vetoes.json').read_bytes())
    histories = json.loads((project.parent/'code/scenarios.json').read_bytes())['panel']
    assert {r['commit'] for r in old.values()} == {vetoes['commit']}
    assert set(vetoes['panel']) == set(histories) == set(old)
    states = coast.panel(717195)
    records = {}
    first = {h+g: [] for h in ARMS for g in ARMS}
    cells = {hg+r: [] for hg in first for r in ARMS}
    for index, row in enumerate(report['runs']):
        names = {k: f"timing-{v}-{row['seed']}" for k, v in ARMS.items()}
        weights = {k: load_file(outputs/old[n]['inputs']['{recipe}']['run_id']/'model.safetensors')
                   for k, n in names.items()}
        traced = {}
        for hg in first:
            h, g = hg
            actions, when = trace(states, weights[h], weights[g])
            np.testing.assert_array_equal(actions[:512], histories[names[h]]['actions'])
            np.testing.assert_array_equal(actions[512:], -actions[:512])
            np.testing.assert_array_equal(when[512:], when[:512])
            np.testing.assert_array_equal(when[:512], vetoes['panel'][names[g]][h])
            if h == g:
                np.testing.assert_array_equal(when[:512], histories[names[h]]['first'])
            first[hg].append(when[:512])
            traced[hg] = actions, when
        for r in ARMS:
            name, record, values = check_subject(outputs, old, states, traced, weights, r, index, report)
            records[name] = record
            for key, value in values.items():
                cells[key].append(value)
    result = summarize({k: np.stack(v) for k, v in cells.items()}, {k: np.stack(v) for k, v in first.items()})
    for pair, change in zip(PAIRS, report['paired_changes'], strict=True):
        prefix = pair[0][:2]
        expected = [math.fsum(k-c)/512 for c, k in zip(cells[prefix+'c'], cells[prefix+'k'], strict=True)]
        np.testing.assert_allclose(change['by_seed'], expected, atol=1e-12, rtol=0)
    return dict(records=records, **result)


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
