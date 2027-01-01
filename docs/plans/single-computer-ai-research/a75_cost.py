"""Compare one joint read against seven separate calls with the same input checks."""
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter

from tuldok_project import v1

METRICS = ['intact', 'lookahead', 'drift', 'feedback', 'ceiling']
PAIRS = [('intact', 'lookahead'), ('intact', 'feedback'), ('lookahead', 'feedback'),
         ('drift', 'feedback'), ('lookahead', 'drift'), ('feedback', 'ceiling'), ('lookahead', 'ceiling')]


def run(project, saved, pin):
    def read(metrics, pairs=None):
        return v1.compare_saved_seed_metrics(
            project, saved, 'depth', metrics, arms=['signal', 'clock'], paired_change='within-arm',
            metric_pairs=pairs, expect_inventory=pin, reading_limit=245760, limit=3)

    def batch():
        return read(METRICS, PAIRS)['paired_changes']

    def separate():
        return [read(pair)['paired_change'] for pair in PAIRS]

    expected = separate()
    if batch() != expected:
        raise ValueError('Different paired results during warmup.')
    times = {'batch': [], 'separate': []}
    for i in range(4):
        for method in ((batch, separate) if i % 2 == 0 else (separate, batch)):
            start = perf_counter()
            actual = method()
            times[method.__name__].append(perf_counter()-start)
            if actual != expected:
                raise ValueError('Different paired results during measurement.')
    return dict(inventory=pin, seconds=times, median={k: statistics.median(v) for k, v in times.items()})


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]), indent=2))
