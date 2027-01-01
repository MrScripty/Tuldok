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
import shift_stats as stats

spec = spec_from_file_location('two_step', Path(__file__).parents[1]/'lookahead/verify.py')
two = module_from_spec(spec)
spec.loader.exec_module(two)
PANELS = range(720601, 720605)
SEEDS = range(301, 325)
SPEEDS = ('base', 'fast')
RULES = ('short', 'deep', 'near', 'reverse', 'chosen', 'equal_near', 'equal_reverse', 'equal_chosen')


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
    extend = dict(short=first < 0, deep=first < 8, near=(first < 8) & (np.abs(short) <= .00075),
                  reverse=(first < 8) & (short <= 0))
    # Use the k-th eligible index as a cutoff, independently of the scheduler.
    for key in ('near', 'reverse'):
        extend['equal_'+key] = np.zeros_like(first, dtype=bool)
    chances = {}
    for t in range(8):
        a, b = [extend[key] & (first == t) for key in ('near', 'reverse')]
        cap = min(a.sum(), b.sum())-(a & b).sum()
        for key, own, other in [('near', a, b), ('reverse', b, a)]:
            only = own & ~other
            extend['equal_'+key] |= own & (other | (only.cumsum() <= cap))
            chances[key, t] = (only, int(cap))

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
    np.testing.assert_array_equal(data['equal_reverse_batches'], data['equal_near_batches'])
    for prefix in ('', 'equal_'):
        scores[prefix+'chosen'] = scores[prefix+rule]
        work[prefix+'chosen'] = work[prefix+rule]
    for key, values in scores.items():
        np.testing.assert_array_equal([saved[key, f'{speed}-{number}-{i}'] for i in range(512)], values)

    # For a fixed vehicle the only choice is whether to use the deep trajectory.
    benefit = scores['short']-scores['deep']
    for key, take in extend.items():
        np.testing.assert_array_equal(scores[key], np.where(take, scores['deep'], scores['short']))
    common = extend['near'] & extend['reverse']
    expected_cost = {}
    for key in ('near', 'reverse'):
        gain = float(benefit[common].sum())
        for t in range(8):
            mask, cap = chances[key, t]
            gain += stats.expected(benefit[mask], cap)
        expected_cost[key] = float(scores['short'].sum())-gain
    expected_cost['chosen'] = expected_cost[rule]
    return dict(work=work, requested={k: int(mask.sum()) for k, mask in extend.items()},
                costs={k: float(x.sum()) for k, x in scores.items()}, expected=expected_cost)


def cell(records, speed, mode):
    fits = [records[s]['panels'][speed] for s in SEEDS]
    panels = [p for rows in fits for p in rows]
    labels = [records[s]['rule'] for s in SEEDS]
    prefix = '' if mode == 'natural' else 'equal_'

    def cost(p, key):
        if key in ('short', 'deep'):
            return p['costs'][key]
        return p['expected'][key] if mode == 'expected' else p['costs'][prefix+key]

    def gain(key):
        return sum(cost(p, 'short')-cost(p, key) for p in panels)

    gaps = [[(cost(p, 'near')-cost(p, 'reverse'))/512 for p in rows] for rows in fits]
    effect = {s: sum(row)/4 for s, row in zip(SEEDS, gaps, strict=True)}
    regret = {s: abs(x) for s, x in effect.items() if x and (x > 0) != (records[s]['rule'] == 'reverse')}
    work = {key: [sum(p['work'][key][i] for p in panels) for i in (0, 1)] for key in RULES}
    extra = work['deep'][1]-work['short'][1]
    deep_gain = gain('deep')
    return dict(decision=stats.decide(gaps, labels), by_seed=effect, wrong=regret,
                regret=sum(regret.values())/len(fits), deep_gain=deep_gain/(512*len(panels)),
                retention=gain('chosen')/deep_gain if deep_gain > 0 else None,
                gain={key: gain(key)/(512*len(panels)) for key in ('near', 'reverse', 'chosen')},
                work={key: work[key] for key in ('short', 'deep', prefix+'near', prefix+'reverse', prefix+'chosen')},
                extra_fraction=(work[prefix+'chosen'][1]-work['short'][1])/extra if extra > 0 else None)


def summarize(records):
    results = {speed: {k: cell(records, speed, k) for k in ('natural', 'equal', 'expected')} for speed in SPEEDS}
    passed = all(row[k]['decision']['passed'] for row in results.values() for k in ('natural', 'equal'))
    fast = results['fast']
    robust = fast['equal']['decision']['passed'] == fast['expected']['decision']['passed']
    return dict(speeds=results, passed_all=passed, same_decision_in_expectation=robust)


def inspect(directory, pin, choices):
    torch.set_num_threads(1)
    starts = np.concatenate([two.lottery.coast.panel(i)[:512] for i in [*range(720401, 720405), *range(720501, 720505), *PANELS]])
    assert len(np.unique(starts, axis=0)) == len(starts) == 6144
    report = v1.verify_saved_benchmark_inputs(directory, 'shift', expect=pin)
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
    assert v1.verify_saved_benchmark_inputs(directory, 'shift', expect=pin) == report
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
