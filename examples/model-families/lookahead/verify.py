"""Check the extra prediction retrospectively using two independently replayed trajectories."""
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
ARMS = ('constant', 'clock')
PANELS = range(717201, 717205)
METHODS = ('intact', 'cheap', 'lookahead', 'matched')
PAIRS = [('intact', 'cheap'), ('intact', 'lookahead'), ('cheap', 'lookahead'), ('matched', 'lookahead')]


def trajectory(states, recorded):
    np.testing.assert_array_equal(recorded[:512], -recorded[512:])
    x, v = states.T
    rows, offers = [], []
    for command in recorded.astype(np.float32).T:
        slow = .9*v
        v = slow+.045*command
        coast = (x+slow)**2+.4*slow**2
        x = x+v
        cost = x*x+.4*(v*v)+.002*(command*command)
        rows.append(cost)
        offers.append((command != 0) & (coast < cost))
    return np.stack(rows, 1), np.stack(offers, 1)


def check_panel(weights, number, data, saved):
    states = lottery.coast.panel(number)
    np.testing.assert_array_equal(states, data['states'])
    zero = data['zero']
    base, intact = lottery.play(states, weights, zero)
    costs, offers = trajectory(states, zero)
    steps = np.arange(10)
    first = np.where(offers & (steps < intact[:, None]), steps, 10).min(1)
    cheap = np.minimum(first, intact)
    paths = {'zero': costs}
    times = {'intact': intact, 'cheap': cheap}
    scores = {}
    for rule in METHODS[:3]:
        if rule == 'lookahead':
            delta = paths['intact'].astype(float)-paths['cheap']
            short = np.where(steps < first[:, None]+2, delta, 0).sum(1)
            times[rule] = np.where(short > 0, cheap, intact)
        when = times[rule]
        np.testing.assert_array_equal(when[512:], when[:512])
        np.testing.assert_array_equal(data[rule+'_first'], when[:512])
        np.testing.assert_array_equal(data[rule+'_offer'], np.full(512, 10) if rule == 'intact' else first[:512])
        calls = 6*len(set(first[first < 9])) if rule == 'lookahead' else 0
        assert int(data[rule+'_extra_calls']) == calls
        actions = data[rule+'_actions']
        total, _ = lottery.play(states, weights, actions, when)
        paths[rule], _ = trajectory(states, actions)
        # Match the saved float32 reduction order, then check physical savings in float64.
        recorded = torch.from_numpy(paths[rule]).sum(1).numpy()[:512].astype(float)
        np.testing.assert_array_equal(recorded, data[rule+'_cost'])
        scores[rule] = torch.from_numpy(costs).sum(1).numpy()[:512].astype(float)-recorded
        np.testing.assert_allclose(scores[rule], base-total, rtol=0, atol=1e-5)

    offered = cheap[:512] < intact[:512]
    kept = times['lookahead'][:512] < intact[:512]
    n, k = int(offered.sum()), int(kept.sum())
    scores['matched'] = ((k*scores['cheap']+(n-k)*scores['intact'])/n if n else scores['intact'])
    for key, expected in scores.items():
        values = [saved[key, f'p{number}-{i}'] for i in range(512)]
        np.testing.assert_allclose(values, expected, atol=1e-12, rtol=0)
    denied = (scores['cheap']-scores['intact'])[offered & ~kept]
    avoided = -math.fsum(denied[denied < 0])/512
    forgone = math.fsum(denied[denied > 0])/512
    levels = {key: math.fsum(values)/512 for key, values in scores.items()}
    assert abs(levels['lookahead']-levels['cheap']-avoided+forgone) <= 1e-12
    return dict(levels=levels, offered=n, blocked=n-k, loss=int((denied < 0).sum()),
                gain=int((denied > 0).sum()), tie=int((denied == 0).sum()), prevented=avoided,
                forgone=forgone, extra_calls=int(data['lookahead_extra_calls']))


def verify_one(weights, directory):
    saved = lottery.scores(directory)
    assert len(saved) == 512*len(PANELS)*len(METHODS)
    rows, hashes = {}, {}
    with np.load(directory/'episodes.npz') as arrays:
        for number in PANELS:
            data = {k.split('_', 1)[1]: arrays[k] for k in arrays.files if k.startswith(str(number)+'_')}
            rows[str(number)] = check_panel(weights, number, data, saved)
            hashes.update({f'{number}_{k}': sha256(v.tobytes()).hexdigest() for k, v in data.items()})
    levels = {k: math.fsum(row['levels'][k] for row in rows.values())/len(rows) for k in METHODS}
    return dict(levels=levels, panels=rows, hashes=hashes)


def summarize(rows):
    assert len(rows) == 32
    changes = {}
    for before, after in PAIRS:
        name = after+'_minus_'+before
        changes[name] = lottery.describe([r['levels'][after]-r['levels'][before] for r in rows])
        changes[name]['panels'] = [math.fsum(r['panels'][str(i)]['levels'][after]-
                                             r['panels'][str(i)]['levels'][before] for r in rows)/32 for i in PANELS]
    old = changes['cheap_minus_intact']
    new = changes['lookahead_minus_intact']
    gain = changes['lookahead_minus_cheap']
    control = changes['lookahead_minus_matched']
    passes = (all(c['mean'] > 0 and c['omit_one_seed'][0] > 0 for c in (gain, control))
              and new['negative'] < old['negative'])
    losses = [201+i for i, (a, b) in enumerate(zip(old['by_seed'], new['by_seed'], strict=True)) if a >= 0 > b]
    worst = min(range(32), key=gain['by_seed'].__getitem__)
    panels = [panel for row in rows for panel in row['panels'].values()]
    counts = {k: sum(p[k] for p in panels) for k in ('offered', 'blocked', 'loss', 'gain', 'tie', 'extra_calls')}
    assert counts['blocked'] == counts['gain']+counts['loss']+counts['tie']
    return dict(changes=changes, passes=passes, new_losses=losses, worst_seed=201+worst,
                worst_change=gain['by_seed'][worst], **counts,
                **{k: math.fsum(p[k] for p in panels)/len(panels) for k in ('prevented', 'forgone')})


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seeds(project, outputs, 'lookahead', 'lookahead', arms=['signal', *ARMS],
                                    limit=1, verify_inputs=True)
    parent = v1.verify_saved_benchmark_inputs(outputs, 'online')
    old = {p['subject']: p for p in parent['products'] if p['run_id'] in parent['roots']}
    assert len(old) == len(parent['roots']) == len(report['verified_inputs']['roots']) == 64
    assert {p['commit'] for p in old.values()} == {'7d9d9d05bb226fbc3c655d0113a7fb2c9d9b2d51'}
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
            checks = verify_one(load_file(outputs/fit/'model.safetensors'), outputs/run)
            records[name] = dict(fit=fit, evaluation=run, parent=old[name]['run_id'], **checks)
            rows.append(checks)
        np.testing.assert_allclose(report['levels'][arm]['by_seed'], [r['levels']['lookahead'] for r in rows],
                                   atol=1e-12, rtol=0)
        summary[arm] = summarize(rows)
    return dict(records=records, summary=summary)


def paired(report, reader):
    for metric, name in zip(reader['metrics'], METHODS, strict=True):
        assert metric['metric'] == name
        for arm in ARMS:
            expected = [report['records'][f'timing-{arm}-{seed}']['levels'][name] for seed in range(201, 233)]
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], expected, atol=1e-12, rtol=0)
    for change, (before, after) in zip(reader['paired_changes'], PAIRS, strict=True):
        assert (change['before'], change['after']) == (before, after)
        levels = []
        for arm in ARMS:
            expected = report['summary'][arm]['changes'][after+'_minus_'+before]
            levels.append(np.array(expected['by_seed']))
            result = change['by_arm'][arm]
            for sign in ('positive', 'negative', 'tied'):
                assert result['seed'][sign] == expected[sign]
            np.testing.assert_allclose([result['mean'], *result['by_seed'], *result['seed']['omit_one_range']],
                                       [expected['mean'], *expected['by_seed'], *expected['omit_one_seed']],
                                       atol=1e-12, rtol=0)
        np.testing.assert_allclose(change['by_seed'], levels[1]-levels[0], atol=1e-12, rtol=0)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify saved results.')
    first, second = map(Path, sys.argv[-2:])
    if sys.argv[1] == '--repeat':
        reports = [json.loads(p.read_bytes()) for p in (first, second)]
        ids = [r.pop(k) for doc in reports for r in doc['records'].values() for k in ('parent', 'fit', 'evaluation')]
        assert len(set(ids)) == len(ids) == 384 and reports[0] == reports[1]
        print(json.dumps(reports[0]['summary'], indent=2, allow_nan=False))
    elif sys.argv[1] == '--paired':
        paired(json.loads(first.read_bytes()), json.loads(second.read_bytes()))
        print('Verified all four changes for both arms and their differences.')
    else:
        print(json.dumps(inspect(first, second), indent=2, allow_nan=False))
