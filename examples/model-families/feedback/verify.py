"""Check feedback against raw weights, independently integrated costs and exact paired effects."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1

spec = importlib.util.spec_from_file_location('coasting_verify', Path(__file__).parents[1]/'coasting/verify.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)

DELAYS = dict(once=0, delay1=1, delay3=3, frozen=10)
RULES = ('zero', *DELAYS)
ORDER = (('zero', 'once'), ('frozen', 'once'), ('frozen', 'zero'), ('delay1', 'once'))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def trajectory(states, actions, weights, rule, zero, first):
    """Find the first opportunity from logits, before looking at the intervened commands."""
    assert actions.shape == (1024, 10) and np.isin(actions, [-1, 0, 1]).all()
    np.testing.assert_array_equal(actions[:512], -actions[512:])
    x, v = states.T
    positions, speeds = [], []
    for step, action in enumerate(actions.T):
        active, direction = prior.command(weights, x, v, 0.)
        choice = active*direction
        if rule == 'zero':
            late, _ = prior.command(weights, x, v, -10/19)
            first[(first == 10) & (choice != 0) & ~late] = step
        else:
            since = step-first
            choice[since == 0] = 0
            hold = (since > 0) & (since <= DELAYS[rule])
            choice[hold] = zero[hold, step]
        np.testing.assert_array_equal(action, choice)
        v = .9*v + .045*action.astype(np.float32)
        x = x+v
        positions.append(x)
        speeds.append(v)
    return np.stack([positions, speeds], axis=-1).transpose(1, 0, 2).astype(float)


def check_displacement(zero, frozen, commands, first):
    # Omitting a single acceleration leaves an exponentially decaying velocity difference.
    elapsed = np.arange(10)-first[:, None]
    pulse = np.where(elapsed == 0, -.045*commands, 0.).sum(1, keepdims=True)
    velocity = np.where(elapsed >= 0, pulse*(.9**elapsed), 0.)
    delta = np.stack([velocity.cumsum(1), velocity], axis=-1)
    np.testing.assert_allclose(frozen-zero, delta, rtol=0, atol=1e-6)


def costs(path, actions):
    position = np.square(path[:, :, 0]).sum(1)
    speed = .4*np.square(path[:, :, 1]).sum(1)
    thrust = .002*np.count_nonzero(actions, axis=1)
    components = dict(position=float(position.mean()), speed=float(speed.mean()), thrust=float(thrust.mean()))
    return (position+speed+thrust).reshape(2, -1).mean(0), components


def verify_subject(directory, weights, states):
    values = json.loads((directory/'results.json').read_bytes())['values']
    scores = {(r['metric'], r['case']): r['value'] for r in values}
    assert len(scores) == len(values) == 512*len(RULES)
    first = np.full(len(states), 10)
    paths, breakdown, levels, arrays = {}, {}, {}, {}
    with np.load(directory/'episodes.npz') as data:
        np.testing.assert_array_equal(data['states'], states)
        zero = data['zero']
        for rule in RULES:
            actions = data[rule]
            arrays[rule] = digest(actions.tobytes())
            paths[rule] = trajectory(states, actions, weights, rule, zero, first)
            total, breakdown[rule] = costs(paths[rule], actions)
            saved = [scores[rule, f'pair-{i}'] for i in range(512)]
            np.testing.assert_allclose(saved, total, rtol=0, atol=1e-5)
            levels[rule] = math.fsum(saved)/512
        check_displacement(paths['zero'], paths['frozen'], zero, first)
        np.testing.assert_array_equal(first[:512], first[512:])
        omitted = first[:512] != 10
        corrected = (data['once'][:512] != data['frozen'][:512]).any(1)
        assert not (corrected & ~omitted).any()
        return dict(scores=digest(json.dumps(values, sort_keys=True).encode()), arrays=arrays,
                    omitted=int(omitted.sum()), corrected=int(corrected.sum()),
                    levels=levels, costs=breakdown)


def summarize(project, outputs, records, levels):
    comparisons = []
    proceed = True
    for before, after in ORDER:
        changes = [math.fsum([levels[before]['clock'][i], -levels[after]['clock'][i],
                             -levels[before]['constant'][i], levels[after]['constant'][i]]) for i in range(32)]
        effect = dict(before=before, after=after, by_seed=changes, mean=math.fsum(changes)/32)
        paired = v1.compare_saved_seed_metrics(
            project, outputs, 'feedback', [before, after], arms=['signal', *prior.ARMS], limit=1,
            expect_inventory=digest((outputs/'products.json').read_bytes()),
            paired_change='independent-seeds' if proceed else 'describe')
        assert [r['seed'] for r in paired['runs']] == list(prior.SEEDS)
        checked = paired['paired_change']
        np.testing.assert_allclose(checked['by_seed'], changes, rtol=0, atol=1e-12)
        assert abs(checked['mean']-effect['mean']) <= 1e-12
        if proceed:
            test = prior.sign_test(changes)
            assert test['p'] == checked['sign_test']['p_two_sided']
            assert [test[k] for k in ('positive', 'negative', 'ties')] == [
                checked['seed'][k] for k in ('positive', 'negative', 'tied')]
            proceed = (effect['mean'] > 0 and test['positive'] > test['negative']
                       and test['p'] is not None and test['p'] < .05)
            effect.update(test=test, passed=proceed)
        comparisons.append(effect)

    def mean(values):
        return math.fsum(values)/32

    summary = {}
    for arm in prior.ARMS:
        rows = [records[f'timing-{arm}-{i}'] for i in prior.SEEDS]
        summary[arm] = dict(omitted=sum(r['omitted'] for r in rows), corrected=sum(r['corrected'] for r in rows),
                            cases=32*512, costs={})
        for key in RULES:
            cost = {k: mean(r['costs'][key][k] for r in rows) for k in ('position', 'speed', 'thrust')}
            cost.update(total=mean(levels[key][arm]), motion=cost['position']+cost['speed'])
            assert abs(cost['motion']+cost['thrust']-cost['total']) < 1e-5
            summary[arm]['costs'][key] = cost
    return dict(arms=summary, comparisons=comparisons)


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'feedback', list(RULES),
                                           arms=['signal', *prior.ARMS], limit=1, verify_inputs=True)
    earlier = v1.verify_saved_benchmark_inputs(outputs, 'coasting')
    old = {row['subject']: row for row in earlier['products'] if row['run_id'] in earlier['roots']}
    assert len(old) == len(report['verified_inputs']['roots']) == 64
    assert [row['seed'] for row in report['runs']] == list(prior.SEEDS)
    states = prior.panel(717195)
    levels = {k: {arm: [] for arm in prior.ARMS} for k in RULES}
    records, fits = {}, set()
    for row in report['runs']:
        for arm in prior.ARMS:
            score = row['arms'][arm]
            subject, run = score['subject'], score['run_id']
            assert subject == f"timing-{arm}-{row['seed']}"
            fit = report['fit_inputs']['by_evaluation'][run]['run_id']
            assert fit == old[subject]['inputs']['{recipe}']['run_id'] and fit not in fits
            fits.add(fit)
            model = outputs/fit/'model.safetensors'
            result = verify_subject(outputs/run, load_file(model), states)
            records[subject] = dict(result, model=digest(model.read_bytes()), fit=fit, evaluation=run)
            for key, value in result['levels'].items():
                levels[key][arm].append(value)
    for metric in report['metrics']:
        for arm in prior.ARMS:
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], levels[metric['metric']][arm],
                                       rtol=0, atol=1e-12)
    return dict(summarize(project, outputs, records, levels), records=records)


def repeat(first, second):
    reports = [json.loads(p.read_bytes()) for p in (first, second)]
    identities = set()
    for report in reports:
        assert len(report['records']) == 64
        for record in report['records'].values():
            for key in ('fit', 'evaluation'):
                identities.add(record.pop(key))
    assert len(identities) == 256 and reports[0] == reports[1]
    return {k: reports[0][k] for k in ('arms', 'comparisons')}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify this study.')
    if sys.argv[1] == '--repeat':
        result = repeat(*map(Path, sys.argv[2:]))
    else:
        result = inspect(*map(Path, sys.argv[1:]))
    print(json.dumps(result, indent=2, allow_nan=False))
