"""Directly time the two alternating depths over a sequence of four batches."""
from itertools import permutations
import json
import math
from pathlib import Path
import sys

import numpy as np
import torch

from measure import controller, drive, policy, roster, starts, timed
from routing_clock import PANELS, SEEDS, twice

METHODS = ('assigned', 'deep_first', 'short_first')


def route(name, index):
    if name == 'assigned':
        return name
    return 'deep' if (name == 'deep_first') == (index % 2 == 0) else 'short'


def block(name, k, chosen, net, batches):
    return [drive(route(name, i), k, chosen, net, batch, n)
            for i, (n, batch) in enumerate(batches)]


@torch.inference_mode()
def measure(directory, copy):
    frozen, runs = roster(directory, copy)
    scores = directory/f'{copy}-transfer'
    chosen = frozen['reverse']
    stride = 1 if copy == 'study' else -1
    orders = list(permutations(METHODS))[::stride]
    fits = []
    for k in SEEDS[::stride]:
        net = controller(scores/runs[k][0]/'model.safetensors', k)
        costs = {}
        with np.load(scores/runs[k][2]/'episodes.npz') as data:
            batches = [(n, starts(data, n)[:512]) for n in PANELS]
            for name in METHODS:
                outputs = block(name, k, chosen, net, batches)
                for i, (n, result) in enumerate(zip(PANELS, outputs, strict=True)):
                    _, rule = policy(route(name, i), k, chosen)
                    for key, value in result.items():
                        np.testing.assert_array_equal(value.numpy(), data[f'{n}-{rule}_{key}'], strict=True)
                costs[name] = math.fsum(float(row['cost'].mean()) for row in outputs)/4
        for name in METHODS:
            block(name, k, chosen, net, batches)
        times = [{name: timed(block, name, k, chosen, net, batches)[1] for name in order}
                 for order in orders]
        fits.append(dict(seed=k, times=times, cost=costs))
    assert roster(directory, copy) == (frozen, runs)
    return dict(copy=copy, runs=runs, fits=fits)


def summarize(record):
    fits = record['fits']
    stride = {'study': 1, 'replay': -1}[record['copy']]
    assert [fit['seed'] for fit in fits] == list(SEEDS[::stride])
    for fit in fits:
        assert [tuple(row) for row in fit['times']] == list(permutations(METHODS))[::stride]
    report = {}
    for method in METHODS:
        report[method] = dict(cost=math.fsum(f['cost'][method] for f in fits)/len(fits))
        for i, label in enumerate(('elapsed_ms', 'thread_ms')):
            total = sum(twice([r[method] for r in f['times']], i) for f in fits)
            report[method][label] = total/2e6
    return report


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for verification.')
    if sys.argv[1] == '--read':
        results = [json.loads(Path(f).read_bytes()) for f in sys.argv[2:]]
        assert [r['copy'] for r in results] == ['study', 'replay']
        assert len({run for r in results for triple in r['runs'].values() for run in triple}) == 144
        a, b = results
        assert [r['cost'] for r in a['fits']] == [r['cost'] for r in reversed(b['fits'])]
        print(json.dumps([summarize(r) for r in results], allow_nan=False, indent=2))
    else:
        print(json.dumps(measure(Path(sys.argv[1]), sys.argv[2]), allow_nan=False))
