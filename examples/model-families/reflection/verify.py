"""Reconstruct decisions and costs from trusted paired steering exports."""
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1

FRESH = ('zero', 'centered', 'symmetric', 'late', 'late_centered', 'late_symmetric')
ARMS = ('constant', 'clock')
SEEDS = range(201, 233)


def summarize(gaps):
    if len(gaps) != 32 or not all(map(math.isfinite, gaps)):
        raise ValueError('Provide 32 finite, paired savings differences.')
    pos, neg = sum(x > 0 for x in gaps), sum(x < 0 for x in gaps)
    n = pos + neg
    p = min(1., 2*sum(math.comb(n, k) for k in range(min(pos, neg)+1))/2**n) if n else None
    mean = math.fsum(gaps)/32
    return dict(mean=mean, positive=pos, negative=neg, ties=32-n, p=p, by_seed=gaps,
                passed=mean > 0 and pos > neg and p is not None and p < .05)


def handover(seed):
    x, v = (torch.rand(2, 512, generator=torch.Generator().manual_seed(seed))*2-1).numpy()
    v *= .18
    for _ in range(10):
        v = v*.9 - .045*np.sign(x+3*v)
        x = x+v
    return np.column_stack([x, v])


def replay(states, commands, weights, key):
    def logits(x, v):
        features = torch.from_numpy(np.column_stack([x, 5*v, np.full_like(x, tick)]))
        hidden = torch.nn.functional.linear(features, weights['0.weight'], weights['0.bias']).tanh()
        return torch.nn.functional.linear(hidden, weights['2.weight'], weights['2.bias']).numpy()

    x, v = states.T
    assert commands.shape == (len(x), 10) and np.isin(commands, [-1, 0, 1]).all()
    tick = -10/19 if key.startswith('late') else 0.
    base = logits(np.zeros_like(x), np.zeros_like(v))[0]
    shift = (base[2]-base[0])/2
    total = np.zeros(len(x), dtype=float)
    for action in commands.T:
        values = logits(x, v)
        if key.endswith('centered'):
            values[:, 0] += shift
            values[:, 2] -= shift
        if key.endswith('symmetric') or key == 'corrected':
            values = (values + logits(-x, -v)[:, ::-1])*.5
            expected = values.argmax(1)-1
            tie = values[:, 0] == values[:, 2]
            expected[tie] = -np.sign(np.where(x == 0, v, x)[tie])
            expected[values[:, 1] == values.max(1)] = 0
        else:
            expected = values.argmax(1)-1
        np.testing.assert_array_equal(action, expected)
        a = action.astype(np.float32)
        v = .9*v + .045*a
        x = x+v
        total += x*x + .4*(v*v) + .002*(a*a)
    return total


def inspect(project, outputs):
    torch.set_num_threads(1)
    report = v1.compare_saved_seed_metrics(project, outputs, 'reflection', list(FRESH),
                                           arms=['signal', *ARMS], limit=1, verify_inputs=True)
    earlier = v1.verify_saved_benchmark_inputs(outputs, 'timing')
    old = {i['subject']: i for i in earlier['products'] if i['run_id'] in earlier['roots']}
    trace = report['verified_inputs']
    assert len(trace['roots']) == 64 and len(old) == 96
    assert [r['seed'] for r in report['runs']] == list(SEEDS)
    fresh, prior = handover(717193), handover(92651)
    states = np.concatenate([fresh, -fresh])
    records, fits = {}, set()
    for row in trace['products']:
        if row['run_id'] not in trace['roots']:
            continue
        subject, run = row['subject'], row['run_id']
        fit = row['inputs']['{recipe}']['run_id']
        assert fit == old[subject]['inputs']['{recipe}']['run_id'] and fit not in fits
        fits.add(fit)
        weights = load_file(outputs/fit/'model.safetensors')
        values = json.loads((outputs/run/'results.json').read_bytes())['values']
        scores = {(r['metric'], r['case']): r['value'] for r in values}
        assert len(scores) == len(values) == 512*len(FRESH)
        original = outputs/old[subject]['run_id']
        baseline = {r['case']: r['value'] for r in json.loads((original/'results.json').read_bytes())['values']
                    if r['metric'] == 'zero'}
        means, conflicts = {}, {}
        with np.load(outputs/run/'episodes.npz') as data, np.load(original/'episodes.npz') as prev:
            np.testing.assert_array_equal(data['fresh'], fresh)
            np.testing.assert_array_equal(data['old'], prior)
            np.testing.assert_array_equal(data['original'], prev['zero'])
            np.testing.assert_array_equal(data['original_cost'], [baseline[f'start-{i}'] for i in range(512)])
            for key in (*FRESH, 'original', 'corrected'):
                paired = key in FRESH
                actions = data[key]
                cost = replay(states if paired else prior, actions, weights, key)
                if paired:
                    conflicts[key] = int((actions[:512] != -actions[512:]).sum())
                    if key.endswith('symmetric'):
                        assert conflicts[key] == 0
                    cost = cost.reshape(2, 512).mean(0)
                    saved = [scores[key, f'pair-{i}'] for i in range(512)]
                else:
                    saved = data[key+'_cost']
                np.testing.assert_allclose(saved, cost, atol=1e-5, rtol=0)
                means[key] = math.fsum(saved)/512
        records[subject] = dict(means=means, conflicts=conflicts, fit=fit, evaluation=run)

    levels = {key: {arm: [records[f'timing-{arm}-{i}']['means'][key] for i in SEEDS] for arm in ARMS}
              for key in (*FRESH, 'original', 'corrected')}
    for metric in report['metrics']:
        for arm in ARMS:
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], levels[metric['metric']][arm],
                                       rtol=0, atol=1e-12)
    gaps = {k: [x-y for x, y in zip(v['clock'], v['constant'], strict=True)] for k, v in levels.items()}
    for metric in report['metrics']:
        contrast, = metric['comparisons']
        assert contrast['candidate'] == 'clock'
        np.testing.assert_allclose(contrast['by_seed'], gaps[metric['metric']], rtol=0, atol=1e-12)
    test = summarize([x-y for x, y in zip(gaps['zero'], gaps['symmetric'], strict=True)])
    return dict(primary=test, levels=levels, runs=records)


def repeat(left, right):
    """Compare two freshly verified reports and their exported artifacts."""
    a, b = (json.loads((base/'report.json').read_bytes()) for base in (left, right))
    assert a['primary'] == b['primary'] and a['levels'] == b['levels']
    assert len(a['runs']) == 64 and a['runs'].keys() == b['runs'].keys()
    for subject, row in a['runs'].items():
        other = b['runs'][subject]
        assert row['means'] == other['means'] and row['conflicts'] == other['conflicts']
        assert row['fit'] != other['fit'] and row['evaluation'] != other['evaluation']
        x, y = left/'outputs', right/'outputs'
        assert (x/row['fit']/'model.safetensors').read_bytes() == (y/other['fit']/'model.safetensors').read_bytes()
        x, y = x/row['evaluation'], y/other['evaluation']
        assert json.loads((x/'results.json').read_bytes())['values'] == json.loads((y/'results.json').read_bytes())['values']
        with np.load(x/'episodes.npz') as first, np.load(y/'episodes.npz') as second:
            assert set(first.files) == set(second.files)
            for key in first.files:
                np.testing.assert_array_equal(first[key], second[key], strict=True)
    return dict(primary=a['primary'], levels=a['levels'])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to verify this study.')
    if sys.argv[1] == '--repeat':
        result = repeat(*map(Path, sys.argv[2:]))
    else:
        result = inspect(*map(Path, sys.argv[1:]))
    print(json.dumps(result, indent=2, allow_nan=False))
