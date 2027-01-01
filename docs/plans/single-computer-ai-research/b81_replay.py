"""Replay saved steering feedback comparisons. Run with the repository on PYTHONPATH."""
import hashlib
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

from tuldok_project import saved_cases, v1


METRICS = ['zero', 'once', 'delay1', 'delay3', 'frozen']
PAIRS = [('zero', 'once'), ('frozen', 'once'), ('frozen', 'zero'), ('delay1', 'once')]


def measure(copy, batch):
    outputs = copy/'outputs'
    args = copy/'workspace/project', outputs, 'feedback'
    options = dict(arms=['signal', 'constant', 'clock'], limit=1,
                   expect_inventory=hashlib.sha256((outputs/'products.json').read_bytes()).hexdigest())
    compare = v1.compare_saved_seed_metrics
    with patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as reads:
        start = time.perf_counter()
        if batch:
            report = compare(*args, METRICS, paired_change='independent-seeds', metric_pairs=PAIRS, **options)
        else:
            report = compare(*args, METRICS, **options)
            report['paired_changes'] = [
                compare(*args, pair, paired_change='independent-seeds', **options)['paired_change']
                for pair in PAIRS]
        elapsed = time.perf_counter()-start
    assert reads.call_count == (64 if batch else 320)
    return report, dict(copy=copy.name, batch=batch, seconds=elapsed, reads=reads.call_count)


def verify(report, expected):
    from itertools import combinations
    from math import isclose

    assert [row['seed'] for row in report['runs']] == list(range(201, 233))
    assert len(report['verified_inputs']['roots']) == 64
    changes = report['paired_changes']
    p = [row['test']['p'] for row in expected]
    for i, (row, oracle) in enumerate(zip(changes, expected, strict=True)):
        assert (row['before'], row['after']) == (oracle['before'], oracle['after']) == PAIRS[i]
        assert all(isclose(x, y, abs_tol=1e-12, rel_tol=0)
                   for x, y in zip(row['by_seed'], oracle['by_seed'], strict=True))
        assert row['sign_test']['p_two_sided'] == p[i]
        # Closed Bonferroni tests on every subset containing the hypothesis.
        adjusted = max(n*min(p[j] for j in subset) for n in range(1, len(p)+1)
                       for subset in combinations(range(len(p)), n) if i in subset)
        assert row['sign_test'].pop('p_holm') == min(1., adjusted)


def replay(root, target):
    from statistics import median

    expected = json.loads((root/'repeat.json').read_bytes())['comparisons']
    for index, name in enumerate(('study', 'replay')):
        elapsed = {False: [], True: []}
        reference = None
        for iteration in range(5):
            first = (iteration+index) % 2 == 1
            for batch in (first, not first):
                report, row = measure(root/name, batch)
                if not iteration:
                    path = target/f"{name}-{'batch' if batch else 'separate'}.json"
                    path.write_text(json.dumps(report, allow_nan=False))
                if batch:
                    verify(report, expected)
                if reference is None:
                    reference = report
                assert report == reference
                print(json.dumps(dict(row, round=iteration)), flush=True)
                if iteration:
                    elapsed[batch].append(row['seconds'])
        saving = 1-median(elapsed[True])/median(elapsed[False])
        print(name, 'median time reduction', saving, file=sys.stderr)
        assert saving >= .4


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for this replay.')
    replay(*map(Path, sys.argv[1:]))
