"""Reconstruct matched work and controller choices from the saved weights."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1
import priority_stats as stats

spec = spec_from_file_location('two_step', Path(__file__).parents[1]/'lookahead/verify.py')
two = module_from_spec(spec)
spec.loader.exec_module(two)
PANELS = range(720701, 720705)
SEEDS = range(301, 325)
SPEEDS = ('base', 'fast')
PRIORITIES = ('order', 'close', 'far')
GATES = ('near', 'reverse')
RULES = ('short', 'deep', *(p+'_'+g for p in PRIORITIES for g in GATES))


def panel(weights, speed, number, data, saved, rule):
    states = two.lottery.coast.panel(number)
    if speed == 'fast':
        states[:, 1] *= 1.5
    np.testing.assert_array_equal(data['states'], states)
    _, intact = two.lottery.play(states, weights, data['zero'])
    _, opportunities = two.trajectory(states, data['zero'])
    tick = np.arange(10)
    first = np.where(opportunities & (tick < intact[:, None]), tick, 10).min(1)
    paths = []
    for key, when in [('intact', intact), ('cheap', np.minimum(first, intact))]:
        two.lottery.play(states, weights, data[key], when)
        paths.append(two.trajectory(states, data[key])[0][:512])
    first, intact = first[:512], intact[:512]
    delta = paths[0].astype(float)-paths[1]
    short, deep = [np.where(tick < first[:, None]+k, delta, 0).sum(1) for k in (2, 4)]
    scores, work = {}, {}
    extend = dict(short=first < 0, deep=first < 8)
    extend.update({key: np.zeros_like(first, dtype=bool) for key in RULES[2:]})
    near, reverse = np.abs(short) <= .00075, short <= 0
    common = near & reverse & (first < 8)
    quotas = []
    # Reconstruct the ranking from simulator costs, independently of the policy.
    for t in range(8):
        a, b = [side & (first == t) for side in (near, reverse)]
        quota = min(a.sum(), b.sum())
        k = int(quota-(a & b).sum())
        for gate, mask in zip(GATES, (a & ~b, b & ~a)):
            ids = np.flatnonzero(mask)
            quotas.append((gate, ids, k))
            for priority, ordering in [('order', ids), ('close', np.abs(short[ids])),
                                       ('far', -np.abs(short[ids]))]:
                take = extend[priority+'_'+gate]
                take |= a & b
                take[ids[ordering.argsort(kind='stable')[:k]]] = True
                assert (take & (first == t)).sum() == quota

    for key, take in extend.items():
        accept = np.where(take, deep, short) > 0
        total = np.where(accept[:, None], paths[1], paths[0])
        scores[key] = torch.from_numpy(total.copy()).sum(1).numpy().astype(float)
        actions = np.where(accept[:, None], data['cheap'][:512], data['intact'][:512])
        batches = []
        for t in range(10):
            batches.extend([512]*4)
            offers, requests = int((first == t).sum()), int(((first == t) & take).sum())
            if t < 9 and offers:
                batches.append(6*offers)
            if requests:
                batches.extend([6*requests]*min(2, 8-t))
        work[key] = [len(batches), sum(batches)]
        expected = dict(first=np.where(accept, first, intact), actions=actions, gap=short, offer=first,
                        extended=take, cost=scores[key], batches=batches)
        for field, value in expected.items():
            np.testing.assert_array_equal(data[key+'_'+field], value)
    for key in RULES[2:]:
        np.testing.assert_array_equal(data[key+'_batches'], data['order_near_batches'])
    for key, values in scores.items():
        np.testing.assert_array_equal([saved[key, f'{speed}-{number}-{i}'] for i in range(512)], values)

    # For a fixed vehicle the only choice is whether to use the deep trajectory.
    benefit = scores['short']-scores['deep']
    for key, take in extend.items():
        np.testing.assert_array_equal(scores[key], np.where(take, scores['deep'], scores['short']))
    totals = {key: float(cost.sum()) for key, cost in scores.items()}
    for gate, mask in zip(GATES, (near, reverse)):
        totals['natural_'+gate] = float(scores['short'].sum()-benefit[mask & (first < 8)].sum())
        residual = float(scores['short'].sum()-benefit[common].sum())
        uniform = best = residual
        for side, ids, k in quotas:
            if gate == side:
                expected, ceiling = stats.bounds(benefit[ids].tolist(), k)
                uniform -= expected
                best -= ceiling
        totals['uniform_'+gate] = uniform
        totals['best_'+gate] = best
        assert best <= min(totals[p+'_'+gate] for p in PRIORITIES)+1e-10 and best <= uniform+1e-10
    for priority in (*PRIORITIES, 'natural', 'uniform', 'best'):
        totals[priority+'_chosen'] = totals[priority+'_'+rule]

    def change(other):
        before, after = extend[other+'_'+rule], extend['close_'+rule]
        added, dropped = benefit[after & ~before], benefit[before & ~after]
        assert len(added) == len(dropped)
        saving = float(added.sum()-dropped.sum())
        assert abs(saving-(totals[other+'_chosen']-totals['close_chosen'])) < 1e-10

        def count(values):
            return dict(slots=len(values), helped=int((values > 0).sum()), hurt=int((values < 0).sum()),
                        gain=float(values.sum()))

        return dict(added=count(added), dropped=count(dropped))

    return dict(work=work['order_near'], costs=totals, swaps={p: change(p) for p in ('order', 'far')})


def summarize(records):
    labels = [records[s]['rule'] for s in SEEDS]

    def assess(speed):
        fits = [records[s]['panels'][speed] for s in SEEDS]
        panels = [p for rows in fits for p in rows]

        def delta(before, after):
            return [[(p['costs'][before]-p['costs'][after])/512 for p in rows] for rows in fits]

        compare = {p: stats.margins(delta(p+'_chosen', 'close_chosen')) for p in ('order', 'far')}
        modes = {}
        for p in (*PRIORITIES, 'natural', 'uniform', 'best'):
            gaps = delta(p+'_near', p+'_reverse')
            row = stats.verdict(gaps, labels)
            row['by_seed'] = dict(zip(SEEDS, (sum(r)/4 for r in gaps), strict=True))
            row['savings'] = {g: sum(map(sum, delta('short', p+'_'+g)))/len(panels) for g in (*GATES, 'chosen')}
            modes[p] = row

        def counts(priority, label):
            swaps = [item['swaps'][priority] for rows, gate in zip(fits, labels) if label == gate for item in rows]
            return {key: {field: sum(item[key][field] for item in swaps) for field in swaps[0][key]}
                    for key in ('added', 'dropped')}

        swaps = {p: {g: counts(p, g) for g in GATES} for p in compare}
        good = all(row['passed'] for row in compare.values())
        return dict(calls=sum(p['work'][0] for p in panels), inputs=sum(p['work'][1] for p in panels),
                    modes=modes, swaps=swaps, compare=compare, priority_passed=good,
                    rescued=good and modes['close']['passed'] and not modes['order']['passed'])

    return {speed: assess(speed) for speed in SPEEDS}


def inspect(directory, pin, choices):
    torch.set_num_threads(1)
    numbers = [first+i for first in (720401, 720501, 720601, 720701) for i in range(4)]
    starts = np.concatenate([two.lottery.coast.panel(i)[:512] for i in numbers])
    # Only the last two validation sets include the paired velocity shift.
    faster = starts[4096:].copy()
    faster[:, 1] *= 1.5
    all_starts = np.concatenate((starts, faster))
    assert len(np.unique(all_starts, axis=0)) == len(all_starts) == 12288
    report = v1.verify_saved_benchmark_inputs(directory, 'priority', expect=pin)
    products = {r['run_id']: r for r in report['products']}
    assert len(products) == 48 and len(report['roots']) == len(choices) == 24
    assert len({products[r]['commit'] for r in report['roots']}) == 1
    assert all(not row['scratch'] and not row['adopted'] for row in products.values())
    records = {}
    for run in report['roots']:
        row = products[run]
        name = row['subject']
        choice = choices[name]
        fit = row['inputs']['{recipe}']['run_id']
        assert fit == choice['fit'] and products[fit]['reference'] == 'recipes/'+name
        assert products[fit]['commit'] == '56af89e0043ef79f891e8dd713cd07fa36ea0903'
        path = directory/fit/'model.safetensors'
        assert sha256(path.read_bytes()).hexdigest() == choice['weights']
        weights = load_file(path, device='cpu')
        seed = int(name.split('-')[-1])
        assert name == f'timing-clock-{seed}' and seed in SEEDS and seed not in records
        assert choice['rule'] in ('near', 'reverse')
        saved = two.lottery.scores(directory/run)
        assert len(saved) == 512*len(PANELS)*len(RULES)*len(SPEEDS)
        panels, hashes = {}, {}
        with np.load(directory/run/'episodes.npz') as arrays:
            for speed in SPEEDS:
                panels[speed] = []
                for number in PANELS:
                    label = f'{speed}-{number}-'
                    data = {k[len(label):]: arrays[k] for k in arrays.files if k.startswith(label)}
                    panels[speed].append(panel(weights, speed, number, data, saved, choice['rule']))
                    hashes.update({label+k: sha256(v.tobytes()).hexdigest() for k, v in data.items()})
        records[seed] = dict(evaluation=run, fit=fit, panels=panels, hashes=hashes,
                             rule=choice['rule'], revision=row['commit'])
    assert len({r['fit'] for r in records.values()}) == len(SEEDS)
    assert v1.verify_saved_benchmark_inputs(directory, 'priority', expect=pin) == report
    return dict(records=records, summary=summarize(records))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify saved results.')
    if sys.argv[1] == '--repeat':
        reports = [json.loads(Path(path).read_bytes()) for path in sys.argv[2:]]
        ids = [r.pop('evaluation') for doc in reports for r in doc['records'].values()]
        assert len(reports) == 2 and len(set(ids)) == 48 and reports[0] == reports[1]
        result = reports[0]['summary']
    else:
        result = inspect(Path(sys.argv[1]), sys.argv[2], json.loads(Path(sys.argv[3]).read_bytes())['choices'])
    print(json.dumps(result, indent=2, allow_nan=False))
