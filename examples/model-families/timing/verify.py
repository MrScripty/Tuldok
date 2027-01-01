"""Check trusted exports, replay all actions and compare 32 sets of three fits."""
import json
import math
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from tuldok_project import v1

METRICS = ('zero', 'fixed', 'moving', 'total')
ARMS = ('clock', 'constant', 'shuffle')
SEEDS = range(201, 233)


def sign_test(deltas):
    if len(deltas) != len(SEEDS) or not all(map(math.isfinite, deltas)):
        raise ValueError('Expected 32 finite differences.')
    wins = sum(v < 0 for v in deltas)
    losses = sum(v > 0 for v in deltas)
    n = wins + losses
    tail = sum(math.comb(n, k) for k in range(min(wins, losses)+1))
    return dict(wins=wins, losses=losses, ties=len(deltas)-n,
                p=min(1., 2*tail/2**n) if n else None)


def replay(state, actions, weights, metric):
    x, v = state.T
    assert np.isin(actions, [-1, 0, 1]).all()
    total = np.zeros(len(x), dtype=float)
    for t, action in enumerate(actions.T, 20-actions.shape[1]):
        time = (19-2*t)/19 if metric == 'moving' else -10/19 if metric == 'fixed' else 0.
        z = np.full_like(x, time)
        features = torch.from_numpy(np.column_stack([x, v*5, z]))
        hidden = torch.nn.functional.linear(features, weights['0.weight'], weights['0.bias']).tanh()
        logits = torch.nn.functional.linear(hidden, weights['2.weight'], weights['2.bias'])
        np.testing.assert_array_equal(logits.argmax(1).numpy()-1, action)
        a = action.astype(np.float32)
        v = v*.9 + .045*a
        x = x+v
        total += x*x + .4*(v*v) + .002*(a*a)
    return total


def inspect(project, outputs):
    torch.set_num_threads(1)
    evidence = v1.verify_saved_benchmark_inputs(outputs, 'timing')
    items = {r['run_id']: r for r in evidence['products']}
    assert len(items) == 192 and len(evidence['roots']) == 96
    report = v1.compare_saved_seed_metrics(project, outputs, 'timing', list(METRICS),
                                           arms=['signal', *ARMS], limit=1)
    assert [r['seed'] for r in report['runs']] == list(SEEDS)
    x, v = (torch.rand(2, 512, generator=torch.Generator().manual_seed(92651))*2-1).numpy()
    v = v*.18
    initial = np.column_stack([x, v])
    for _ in range(10):
        v = v*.9 - .045*np.sign(x+3*v)
        x = x+v
    mid = np.column_stack([x, v])
    records, streams, fits = {}, {}, set()
    for run in evidence['roots']:
        row = items[run]
        subject = row['subject']
        prefix, signal, number = subject.split('-')
        assert prefix == 'timing'
        seed = int(number)
        assert seed in SEEDS and signal in ARMS and subject not in records
        fit = row['inputs']['{recipe}']['run_id']
        assert fit not in fits and items[fit]['reference'] == 'recipes/'+subject
        fits.add(fit)
        detail = json.loads((outputs/fit/'fit.json').read_bytes())
        assert detail['updates'] == 360 and detail['trainable'] == 171
        trace = [json.loads(line) for line in (outputs/fit/'trace.jsonl').read_text().splitlines()]
        assert [t['step'] for t in trace] == list(range(1, 361))
        draws = [t['draws'] for t in trace]
        assert draws == streams.setdefault(seed, draws)
        weights = load_file(outputs/fit/'model.safetensors')
        values = json.loads((outputs/run/'results.json').read_bytes())['values']
        scores = {(v['case'], v['metric']): v['value'] for v in values}
        assert len(scores) == len(values) == 2048
        means = {}
        with np.load(outputs/run/'episodes.npz') as data:
            np.testing.assert_array_equal(initial, data['initial'])
            np.testing.assert_array_equal(mid, data['mid'])
            for key in METRICS:
                whole = key == 'total'
                assert data[key].shape == (512, 20 if whole else 10)
                cost = replay(initial if whole else mid, data[key], weights, key)
                saved = [scores[f'start-{i}', key] for i in range(512)]
                np.testing.assert_allclose(saved, cost, atol=1e-5, rtol=0)
                means[key] = math.fsum(saved)/512
        records[subject] = dict(fit=fit, evaluation=run, weights=detail['weights'], means=means)
    assert len({r['weights'] for r in records.values()}) == 96
    summary = {}
    for metric in report['metrics']:
        key = metric['metric']
        levels = {arm: [records[f'timing-{arm}-{s}']['means'][key] for s in SEEDS] for arm in ARMS}
        for arm in ARMS:
            np.testing.assert_allclose(metric['levels'][arm]['by_seed'], levels[arm], atol=1e-12, rtol=0)
        result = summary[key] = dict(means={k: math.fsum(v)/len(SEEDS) for k, v in levels.items()})
        for comparison in metric['comparisons']:
            arm = comparison['candidate']
            gaps = [x-y for x, y in zip(levels['clock'], levels[arm], strict=True)]
            np.testing.assert_allclose(gaps, -np.array(comparison['by_seed']), atol=1e-12, rtol=0)
            result[arm] = dict(clock_minus_arm=math.fsum(gaps)/len(SEEDS), by_seed=gaps)
    decide(summary['zero'])
    return dict(summary=summary, runs=records)


def decide(primary):
    for arm in ('constant', 'shuffle'):
        result = primary[arm]
        test = sign_test(result['by_seed'])
        passed = (result['clock_minus_arm'] < 0 and test['wins'] > test['losses']
                  and test['p'] is not None and test['p'] < .05)
        result.update(test, passed=passed)
        if not passed:
            break


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to check the study.')
    print(json.dumps(inspect(*map(Path, sys.argv[1:])), indent=2, allow_nan=False))
