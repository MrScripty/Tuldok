"""Independent CPU replay of the closed-loop decisions and ordered comparisons."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1


RULES = ('zero', 'late', 'gate', 'direction', 'veto', 'once')
ARMS = ('constant', 'clock')
SEEDS = range(201, 233)
ORDER = (('zero', 'gate'), ('direction', 'gate'), ('zero', 'veto'), ('zero', 'once'))


def panel(number):
    x, v = (torch.rand(2, 512, generator=torch.Generator().manual_seed(number))*2-1).numpy()
    v *= .18
    for _ in range(10):
        v = v*.9 - .045*np.sign(x+3*v)
        x = x+v
    starts = np.column_stack([x, v])
    return np.concatenate([starts, -starts])


def command(weights, x, v, tick):
    def scores(x, v):
        inputs = torch.from_numpy(np.column_stack([x, v*5, np.full_like(x, tick)]))
        h = torch.nn.functional.linear(inputs, weights['0.weight'], weights['0.bias']).tanh()
        return torch.nn.functional.linear(h, weights['2.weight'], weights['2.bias']).numpy()

    values = .5*(scores(x, v) + scores(-x, -v)[:, ::-1])
    direction = values[:, ::2].argmax(1)*2-1
    tie = values[:, 0] == values[:, 2]
    direction[tie] = -np.sign(np.where(x == 0, v, x)[tie])
    active = values[:, 1] < values.max(1)
    return active, direction


def replay(states, recorded, weights, key):
    assert recorded.shape == (1024, 10) and np.isin(recorded, [-1, 0, 1]).all()
    np.testing.assert_array_equal(recorded[512:], -recorded[:512])
    x, v = states.T
    opportunities = np.zeros(len(x), dtype=int)
    total = np.zeros(len(x), dtype=float)
    for action in recorded.T:
        active, thrust = command(weights, x, v, 0.)
        late, turn = command(weights, x, v, -10/19)
        expected = active*thrust
        if key == 'late':
            expected = late*turn
        elif key == 'gate':
            expected = late*thrust
        elif key == 'direction':
            expected = active*turn
        elif key == 'veto':
            expected = late*expected
        elif key == 'once':
            eligible = (expected != 0) & ~late
            opportunities += eligible
            expected[eligible & (opportunities == 1)] = 0
        else:
            assert key == 'zero'
        np.testing.assert_array_equal(action, expected)
        a = action.astype(np.float32)
        v = .9*v + .045*a
        x = x+v
        total += x*x + .4*(v*v) + .002*(a*a)
    return total.reshape(2, -1).mean(0)


def sign_test(changes):
    positive = sum(x > 0 for x in changes)
    negative = sum(x < 0 for x in changes)
    n = positive+negative
    p = None
    if n:
        tail = sum(math.comb(n, k) for k in range(min(positive, negative)+1))
        p = min(1., 2*tail/2**n)
    return dict(positive=positive, negative=negative, ties=len(changes)-n, p=p)


def comparisons(levels):
    results, proceed = [], True
    for before, after in ORDER:
        def difference(i):
            return math.fsum([levels[before]['clock'][i], -levels[after]['clock'][i],
                              -levels[before]['constant'][i], levels[after]['constant'][i]])
        changes = [difference(i) for i in range(32)]
        if not all(map(math.isfinite, changes)):
            raise ValueError('Use finite costs.')
        result = dict(before=before, after=after, by_seed=changes, mean=math.fsum(changes)/32)
        if proceed:
            test = sign_test(changes)
            proceed = (result['mean'] > 0 and test['positive'] > test['negative']
                       and test['p'] is not None and test['p'] < .05)
            result.update(test=test, passed=proceed)
        results.append(result)
    return results


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'coasting', list(RULES),
                                           arms=['signal', *ARMS], limit=1, verify_inputs=True)
    earlier = v1.verify_saved_benchmark_inputs(outputs, 'reflection')
    old = {row['subject']: row for row in earlier['products'] if row['run_id'] in earlier['roots']}
    assert len(old) == len(report['verified_inputs']['roots']) == 64
    assert [row['seed'] for row in report['runs']] == list(SEEDS)
    fresh, prior = panel(717194), panel(717193)
    levels = {k: {arm: [] for arm in ARMS} for k in RULES}
    records, fits = {}, set()
    for row in report['runs']:
        for arm in ARMS:
            score = row['arms'][arm]
            subject, run = score['subject'], score['run_id']
            assert subject == f"timing-{arm}-{row['seed']}"
            fit = report['fit_inputs']['by_evaluation'][run]['run_id']
            assert fit == old[subject]['inputs']['{recipe}']['run_id'] and fit not in fits
            fits.add(fit)
            model = outputs/fit/'model.safetensors'
            weights = load_file(model)
            values = json.loads((outputs/run/'results.json').read_bytes())['values']
            scores = {(r['metric'], r['case']): r['value'] for r in values}
            assert len(scores) == len(values) == 512*len(RULES)
            origin = outputs/old[subject]['run_id']
            with np.load(outputs/run/'episodes.npz') as data, np.load(origin/'episodes.npz') as previous:
                np.testing.assert_array_equal(data['fresh'], fresh)
                np.testing.assert_array_equal(data['old'], prior)
                np.testing.assert_array_equal(data['old_zero'], previous['symmetric'])
                np.testing.assert_array_equal(data['old_late'], previous['late_symmetric'])
                for key in RULES:
                    costs = replay(fresh, data[key], weights, key)
                    saved = [scores[key, f'pair-{i}'] for i in range(512)]
                    np.testing.assert_allclose(costs, saved, atol=1e-5, rtol=0)
                    levels[key][arm].append(math.fsum(saved)/512)
                arrays = {k: sha256(data[k].tobytes()).hexdigest() for k in data.files}
            records[subject] = dict(model=sha256(model.read_bytes()).hexdigest(), arrays=arrays,
                                    scores=sha256(json.dumps(values, sort_keys=True).encode()).hexdigest(),
                                    evaluation=run, fit=fit)
    for metric in report['metrics']:
        level = levels[metric['metric']]
        for arm in ARMS:
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], level[arm], rtol=0, atol=1e-12)
        contrast, = metric['comparisons']
        expected = np.subtract(level['clock'], level['constant'])
        np.testing.assert_allclose(contrast['by_seed'], expected, rtol=0, atol=1e-12)
    means = {k: {arm: math.fsum(v)/32 for arm, v in arms.items()} for k, arms in levels.items()}
    return dict(means=means, comparisons=comparisons(levels), levels=levels, records=records)


def repeat(first, second):
    reports = [json.loads(p.read_bytes()) for p in (first, second)]
    runs = []
    for report in reports:
        rows = report['records']
        assert len(rows) == 64
        identifiers = [row.pop(key) for row in rows.values() for key in ('fit', 'evaluation')]
        assert len(set(identifiers)) == 128
        runs.extend(identifiers)
    assert len(set(runs)) == 256 and reports[0] == reports[1]
    return dict(means=reports[0]['means'], comparisons=reports[0]['comparisons'])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify this study.')
    if sys.argv[1] == '--repeat':
        result = repeat(*map(Path, sys.argv[2:]))
    else:
        result = inspect(*map(Path, sys.argv[1:]))
    print(json.dumps(result, indent=2, allow_nan=False))
