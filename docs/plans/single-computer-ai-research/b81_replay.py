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


if __name__ == '__main__':
    copy, target = map(Path, sys.argv[1:])
    result, row = measure(copy, False)
    target.write_text(json.dumps(result, allow_nan=False))
    print(json.dumps(row))
