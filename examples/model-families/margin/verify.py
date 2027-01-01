"""Check online policies independently from the two fully simulated paths."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from random import Random
from statistics import mean
import sys

import numpy as np
from safetensors import safe_open
import torch

from tuldok_project import v1

spec = spec_from_file_location('lookahead', Path(__file__).parents[1]/'lookahead/verify.py')
two = module_from_spec(spec)
spec.loader.exec_module(two)
RULES = ('short', 'deep', 'close', 'far', 'random')
PANELS = range(719301, 719305)
PAIRS = [('short', k) for k in (*RULES[1:], 'uniform')] + [('uniform', k) for k in RULES[2:]]


def allocation(first, gap, number):
    masks = {rule: np.zeros(len(first), dtype=bool) for rule in RULES}
    fraction = np.zeros(len(first))
    for t in range(8):
        ids = np.flatnonzero(first == t).tolist()
        if not ids:
            continue
        k = len(ids)//4
        fraction[ids] = k/len(ids)
        masks['deep'][ids] = True
        for name, sign in [('close', 1), ('far', -1)]:
            chosen = sorted(ids, key=lambda i: (sign*abs(gap[i]), i))[:k]
            masks[name][chosen] = True
        masks['random'][Random(10*number+t).sample(ids, k)] = True
    return masks, fraction


def work(first, mask):
    active = first[first < 9]
    extended = first[mask]
    extra = np.minimum(2, 8-extended)
    calls = 40 + len(set(active)) + sum(min(2, 8-int(t)) for t in set(extended))
    rows = 40*len(first) + 6*(len(active)+int(extra.sum()))
    return [calls, rows]


def check_panel(weights, number, data, saved):
    states = two.lottery.coast.panel(number)
    np.testing.assert_array_equal(states, data['states'])
    _, intact = two.lottery.play(states, weights, data['zero'])
    _, offers = two.trajectory(states, data['zero'])
    steps = np.arange(10)
    first = np.where(offers & (steps < intact[:, None]), steps, 10).min(1)
    paths = []
    for key, when in [('intact', intact), ('cheap', np.minimum(intact, first))]:
        two.lottery.play(states, weights, data[key], when)
        paths.append(two.trajectory(states, data[key])[0][:512])
    first, intact = first[:512], intact[:512]
    np.testing.assert_array_equal(data['offer'], first)
    delta = paths[0].astype(float)-paths[1]
    short, deep = [np.where(steps < first[:, None]+k, delta, 0).sum(1) for k in (2, 4)]
    np.testing.assert_array_equal(data['gap'], short)
    masks, fraction = allocation(first, short, number)
    scores, usage, changes = {}, {}, {}
    for rule, extend in masks.items():
        accept = np.where(extend, deep, short) > 0
        total = np.where(accept[:, None], paths[1], paths[0])
        scores[rule] = torch.from_numpy(total.copy()).sum(1).numpy().astype(float)
        commands = np.where(accept[:, None], data['cheap'][:512], data['intact'][:512])
        usage[rule] = work(first, extend)
        expected = dict(first=np.where(accept, first, intact), actions=commands,
                        extended=extend, cost=scores[rule], work=usage[rule])
        for key, value in expected.items():
            np.testing.assert_array_equal(data[rule+'_'+key], value)
        gain = scores['short']-scores[rule]
        changes[rule] = dict(help=int((gain > 0).sum()), hurt=int((gain < 0).sum()),
                             gain=float(gain[gain > 0].sum()), loss=float(-gain[gain < 0].sum()),
                             extended=int(extend.sum()))
    assert usage['close'] == usage['far'] == usage['random']
    scores['uniform'] = (1-fraction)*scores['short']+fraction*scores['deep']
    for key, expected in scores.items():
        actual = [saved[key, f'p{number}-{i}'] for i in range(512)]
        np.testing.assert_allclose(actual, expected, atol=1e-12, rtol=0)
    effects = {a+'_'+b: float((scores[a]-scores[b]).mean()) for a, b in PAIRS}
    return dict(effects=effects, work=usage, changes=changes)


def describe(values):
    return dict(mean=mean(values), wins=sum(v > 0 for v in values), losses=sum(v < 0 for v in values),
                omit=[min((sum(values)-v)/(len(values)-1) for v in values),
                      max((sum(values)-v)/(len(values)-1) for v in values)], by_seed=values)


def summarize(records):
    fits = [records[s]['panels'] for s in range(301, 325)]
    rows = [p for fit in fits for p in fit]
    usage = {k: [sum(p['work'][k][i] for p in rows) for i in (0, 1)] for k in RULES}
    changes = {k: {f: sum(p['changes'][k][f] for p in rows) for f in rows[0]['changes'][k]} for k in RULES}
    gains = {}
    for key in rows[0]['effects']:
        by_fit = [[p['effects'][key] for p in fit] for fit in fits]
        gains[key] = dict(**describe([mean(vals) for vals in by_fit]), panels=list(map(mean, zip(*by_fit))))
    full = gains['short_deep']['mean']
    share = gains['short_close']['mean']/full if full > 0 else None
    fraction = (usage['close'][1]-usage['short'][1])/(usage['deep'][1]-usage['short'][1])
    preferred = (all(min(gains[k]['panels']+gains[k]['omit']) > 0 for k in ('short_close', 'uniform_close'))
                 and gains['uniform_close']['wins'] >= 18 and share is not None and share >= .5 and fraction <= .25)
    return dict(effects=gains, work=usage, changes=changes, share=share, fraction=fraction, prefer_close=preferred)


def inspect(directory, pin):
    torch.set_num_threads(1)
    report = v1.verify_saved_benchmark_inputs(directory, 'margin', expect=pin)
    products = {p['run_id']: p for p in report['products']}
    assert len(products) == 48 and len(report['roots']) == 24
    assert len({products[r]['commit'] for r in report['roots']}) == 1
    assert all(not r['scratch'] and not r['adopted'] for r in products.values())
    records = {}
    for run in report['roots']:
        row = products[run]
        fit = row['inputs']['{recipe}']['run_id']
        assert products[fit]['reference'] == 'recipes/'+row['subject']
        with safe_open(directory/fit/'model.safetensors', framework='pt', device='cpu') as f:
            cfg = json.loads(f.metadata()['settings'])
            weights = {k: f.get_tensor(k) for k in f.keys()}
        seed = cfg['seed']
        assert cfg['signal'] == 'clock' and cfg['steps'] == 360 and cfg['batch'] == 64
        assert row['subject'] == f'timing-clock-{seed}' and seed not in records
        saved = two.lottery.scores(directory/run)
        assert len(saved) == 512*len(PANELS)*(len(RULES)+1)
        hashes = {k: sha256(v.numpy().tobytes()).hexdigest() for k, v in weights.items()}
        panels = []
        with np.load(directory/run/'episodes.npz') as arrays:
            for number in PANELS:
                data = {k.split('_', 1)[1]: arrays[k] for k in arrays.files if k.startswith(str(number)+'_')}
                panels.append(check_panel(weights, number, data, saved))
                hashes.update({f'{number}_{k}': sha256(v.tobytes()).hexdigest() for k, v in data.items()})
        records[seed] = dict(evaluation=run, fit=fit, panels=panels, hashes=hashes, revision=row['commit'])
    assert len({r['fit'] for r in records.values()}) == 24
    assert v1.verify_saved_benchmark_inputs(directory, 'margin', expect=pin) == report
    return dict(records=records, summary=summarize(records))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify saved results.')
    if sys.argv[1] == '--repeat':
        reports = [json.loads(Path(path).read_bytes()) for path in sys.argv[2:]]
        runs = [r.pop('evaluation') for d in reports for r in d['records'].values()]
        assert len(reports) == 2 and len(set(runs)) == 48 and reports[0] == reports[1]
        result = reports[0]['summary']
    else:
        result = inspect(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(result, indent=2, allow_nan=False))
