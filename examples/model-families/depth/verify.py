"""Replay steering decisions from two complete paths without the online planner."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch

from tuldok_project import v1

spec = spec_from_file_location('two_step', Path(__file__).parents[1]/'lookahead/verify.py')
two = module_from_spec(spec)
spec.loader.exec_module(two)
PANELS = range(718301, 718305)
SEEDS = range(301, 325)
METHODS = ('intact', 'lookahead', 'drift', 'feedback', 'ceiling')
PAIRS = (('intact', 'lookahead'), ('intact', 'feedback'), ('lookahead', 'feedback'),
         ('drift', 'feedback'), ('lookahead', 'drift'), ('feedback', 'ceiling'),
         ('lookahead', 'ceiling'))


def choose(states, first, branches, rule):
    # After the first offer only two actual command sequences are possible.
    steps = np.arange(10)
    stop = first[:, None]+(2 if rule == 'lookahead' else 4)
    paths = []
    for actions in branches:
        if rule == 'drift':
            actions = np.where(steps < first[:, None]+2, actions, 0)
        costs, _ = two.trajectory(states, actions)
        paths.append(np.where(steps < stop, costs, 0))
    return (paths[0].astype(float)-paths[1]).sum(1) > 0


def check_panel(weights, number, data, saved):
    states = two.lottery.coast.panel(number)
    np.testing.assert_array_equal(states, data['states'])
    zero = data['zero']
    base, intact = two.lottery.play(states, weights, zero)
    costs, offers = two.trajectory(states, zero)
    first = np.where(offers & (np.arange(10) < intact[:, None]), np.arange(10), 10).min(1)
    cheap = np.minimum(first, intact)
    times = {'intact': intact, 'cheap': cheap}
    calls = {}
    scores = {}
    hits = sorted(set(first[first < 9]))
    for rule in ('intact', 'cheap', 'lookahead', 'drift', 'feedback'):
        if rule not in times:
            accept = choose(states, first, [data['intact_actions'], data['cheap_actions']], rule)
            times[rule] = np.where(accept, cheap, intact)
        when = times[rule]
        np.testing.assert_array_equal(data[rule+'_first'], when[:512])
        np.testing.assert_array_equal(data[rule+'_offer'], np.full(512, 10) if rule == 'intact' else first[:512])
        count = sum(min(3, 9-int(t)) for t in hits) if rule == 'feedback' else len(hits)
        calls[rule] = 0 if rule in ('intact', 'cheap') else count*6
        assert int(data[rule+'_extra_calls']) == calls[rule]
        actions = data[rule+'_actions']
        actual, _ = two.lottery.play(states, weights, actions, when)
        path, _ = two.trajectory(states, actions)
        total = torch.from_numpy(path).sum(1).numpy()[:512].astype(float)
        np.testing.assert_array_equal(total, data[rule+'_cost'])
        scores[rule] = torch.from_numpy(costs).sum(1).numpy()[:512].astype(float)-total
        np.testing.assert_allclose(scores[rule], base-actual, rtol=0, atol=1e-5)
    scores['ceiling'] = np.maximum(scores['intact'], scores.pop('cheap'))
    for key, expected in scores.items():
        np.testing.assert_array_equal([saved[key, f'p{number}-{i}'] for i in range(512)], expected)
        assert np.all(expected <= scores['ceiling'])
    changes = {}
    for before in ('lookahead', 'drift'):
        diff = scores['feedback']-scores[before]
        changed = (times['feedback'] != times[before])[:512]
        assert not np.any(diff[~changed])
        changes[before] = dict(changed=int(changed.sum()), helped=int((diff > 0).sum()),
                               hurt=int((diff < 0).sum()), tied=int(((diff == 0) & changed).sum()),
                               saved=float(diff[diff > 0].sum()), lost=float(-diff[diff < 0].sum()))
    return dict(levels={k: float(v.mean()) for k, v in scores.items()}, changes=changes, calls=calls)


def summarize(records):
    assert sorted(records) == list(SEEDS)
    changes = {}
    for before, after in PAIRS:
        panels = np.array([[records[s]['panels'][p]['levels'][after]-records[s]['panels'][p]['levels'][before]
                            for p in PANELS] for s in SEEDS])
        values = panels.mean(1).tolist()
        worst = int(np.argmin(values))
        changes[after+'_minus_'+before] = dict(two.lottery.describe(values), panels=panels.mean(0).tolist(),
                                              worst_seed=SEEDS[worst], worst=values[worst])
    old, new = (changes[k+'_minus_intact']['by_seed'] for k in ('lookahead', 'feedback'))
    losses = [s for s, a, b in zip(SEEDS, old, new, strict=True) if a >= 0 > b]
    passes = not losses and all(changes['feedback_minus_'+k]['omit_one_seed'][0] > 0
                                for k in ('lookahead', 'drift'))
    rows = [records[s]['panels'][p] for s in SEEDS for p in PANELS]
    calls = {k: sum(r['calls'][k] for r in rows) for k in rows[0]['calls']}
    switches = {k: {field: math.fsum(r['changes'][k][field] for r in rows)
                    for field in rows[0]['changes'][k]} for k in ('lookahead', 'drift')}
    return dict(changes=changes, extra_calls=calls, switches=switches, new_losses=losses, prefer_feedback=passes)


def inspect(directory, pin):
    torch.set_num_threads(1)
    report = v1.verify_saved_benchmark_inputs(directory, 'depth', expect=pin)
    products = {row['run_id']: row for row in report['products']}
    assert len(products) == 48 and len(report['roots']) == 24
    assert len({row['commit'] for row in products.values()}) == 1
    assert all(not row['scratch'] and not row['adopted'] for row in products.values())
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
        assert len(saved) == 512*len(PANELS)*len(METHODS)
        hashes = {k: sha256(v.numpy().tobytes()).hexdigest() for k, v in weights.items()}
        panels = {}
        with np.load(directory/run/'episodes.npz') as arrays:
            for number in PANELS:
                data = {k.split('_', 1)[1]: arrays[k] for k in arrays.files if k.startswith(str(number)+'_')}
                panels[number] = check_panel(weights, number, data, saved)
                hashes.update({f'{number}_{k}': sha256(v.tobytes()).hexdigest() for k, v in data.items()})
        records[seed] = dict(evaluation=run, fit=fit, panels=panels, hashes=hashes, revision=row['commit'])
    assert len({r['fit'] for r in records.values()}) == len(SEEDS)
    return dict(records=records, summary=summarize(records))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify saved results.')
    if sys.argv[1] == '--repeat':
        reports = [json.loads(Path(path).read_bytes()) for path in sys.argv[2:]]
        ids = [r.pop(k) for doc in reports for r in doc['records'].values() for k in ('fit', 'evaluation')]
        assert len(reports) == 2 and len(set(ids)) == 96 and reports[0] == reports[1]
        result = reports[0]['summary']
    else:
        result = inspect(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(result, indent=2, allow_nan=False))
