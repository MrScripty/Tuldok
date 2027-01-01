"""Reconstruct both possible trips and both selection rules from the saved weights."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1
import choice_stats as stats

spec = spec_from_file_location('two_step', Path(__file__).parents[1]/'lookahead/verify.py')
two = module_from_spec(spec)
spec.loader.exec_module(two)
PANELS = range(720501, 720505)
SEEDS = range(301, 325)
RULES = ('short', 'deep', 'near', 'reverse', 'chosen')


def consequences(values):
    return dict(n=len(values), helped=int((values > 0).sum()), hurt=int((values < 0).sum()),
                saved=float(values[values > 0].sum()), lost=float(-values[values < 0].sum()))


def panel(weights, number, data, saved, rule):
    states = two.lottery.coast.panel(number)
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
    for key, take in extend.items():
        accept = np.where(take, deep, short) > 0
        total = np.where(accept[:, None], paths[1], paths[0])
        costs = scores[key] = torch.from_numpy(total.copy()).sum(1).numpy().astype(float)
        actions = np.where(accept[:, None], data['cheap'][:512], data['intact'][:512])
        steps = np.minimum(9-first, np.where(take, 3, 1)).clip(min=0)
        calls = sum(int(steps[first == i].max(initial=0)) for i in range(9))
        work[key] = [40+calls, int(40*512+6*steps.sum())]
        expected = dict(first=np.where(accept, first, intact), actions=actions, gap=short, offer=first,
                        extended=take, cost=costs, work=work[key])
        for field, value in expected.items():
            np.testing.assert_array_equal(data[key+'_'+field], value)
    scores['chosen'], work['chosen'] = scores[rule], work[rule]
    for key, values in scores.items():
        np.testing.assert_array_equal([saved[key, f'p{number}-{i}'] for i in range(512)], values)

    gap = scores['near']-scores['reverse']
    saving = scores['short']-scores['deep']
    r, n = extend['reverse'], extend['near']
    np.testing.assert_array_equal(gap, np.where(r & ~n, saving, np.where(n & ~r, -saving, 0)))
    # Count help and harm relative to short, so the near term is subtracted.
    groups = {}
    for key, mask in [('reverse', r & ~n), ('near', n & ~r)]:
        groups[key] = [consequences(saving[mask & (first == i)]) for i in range(8)]
    return dict(**{k: float(v.sum()) for k, v in scores.items()}, work=work, groups=groups,
                rows=work[rule][1]-work['short'][1], extra=work['deep'][1]-work['short'][1])


def aggregate(panels):
    groups = {}
    for key in ('near', 'reverse'):
        groups[key] = [{k: sum(p['groups'][key][i][k] for p in panels)
                        for k in ('n', 'helped', 'hurt', 'saved', 'lost')} for i in range(8)]
    wins = sum(r['helped']+n['hurt'] for r, n in zip(groups['reverse'], groups['near']))
    losses = sum(n['helped']+r['hurt'] for r, n in zip(groups['reverse'], groups['near']))
    by_tick = [r['saved']-r['lost']-n['saved']+n['lost'] for r, n in zip(groups['reverse'], groups['near'])]
    assert abs(sum(by_tick)-sum(p['near']-p['reverse'] for p in panels)) < 1e-10
    return dict(reverse_better=wins, near_better=losses, groups=groups, advantage_by_tick=by_tick)


def summarize(records):
    fits = [list(records[s]['panels'].values()) for s in SEEDS]
    panels = [p for fit in fits for p in fit]
    selected = [records[s]['rule'] == 'reverse' for s in SEEDS]
    assert sum(selected) == 8
    gaps = [sum(p['near']-p['reverse'] for p in fit) for fit in fits]
    work = {k: [sum(p['work'][k][i] for p in panels) for i in (0, 1)] for k in RULES}
    per_fit = {}
    for seed, fit, gap in zip(SEEDS, fits, gaps, strict=True):
        counts = aggregate(fit)
        per_fit[seed] = dict(rule=records[seed]['rule'], gap=gap/2048,
                             count=counts['reverse_better']-counts['near_better'])
    return dict(decision=stats.decide(fits), rank=stats.rank(gaps, selected), work=work,
                consequences=aggregate(panels), per_fit=per_fit)


def inspect(directory, pin, choices):
    torch.set_num_threads(1)
    starts = np.concatenate([two.lottery.coast.panel(i)[:512] for i in [*range(720401, 720405), *PANELS]])
    assert len(np.unique(starts, axis=0)) == len(starts) == 4096
    report = v1.verify_saved_benchmark_inputs(directory, 'choice', expect=pin)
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
        assert len(saved) == 512*len(PANELS)*len(RULES)
        panels, hashes = {}, {}
        with np.load(directory/run/'episodes.npz') as arrays:
            for number in PANELS:
                data = {k.split('_', 1)[1]: arrays[k] for k in arrays.files if k.startswith(str(number)+'_')}
                panels[number] = panel(weights, number, data, saved, choice['rule'])
                hashes.update({f'{number}_{k}': sha256(v.tobytes()).hexdigest() for k, v in data.items()})
        records[seed] = dict(evaluation=run, fit=fit, panels=panels, hashes=hashes,
                             rule=choice['rule'], revision=row['commit'])
    assert len({r['fit'] for r in records.values()}) == len(SEEDS)
    assert v1.verify_saved_benchmark_inputs(directory, 'choice', expect=pin) == report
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
