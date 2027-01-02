"""Account for caller and helper work on the M19 prototype. No changes to product files."""
from concurrent.futures import Future, ThreadPoolExecutor
from itertools import permutations
import json
from pathlib import Path
import sys
from threading import get_ident
from time import perf_counter_ns, thread_time_ns
from unittest.mock import patch

from m15_drift import tasks, require
from tuldok_project import inside, inside_weights as weights


def concurrency(events):
    boundaries = []
    for kind, start, end, _ in events:
        if kind in ('caller', 'helper'):
            boundaries.extend([(start, kind, 1), (end, kind, -1)])
    active = dict(caller=0, helper=0)
    peak = overlap = last = 0
    for stamp, kind, delta in sorted(boundaries):
        if all(active.values()):
            overlap += stamp - last
        active[kind] += delta
        last = stamp
        peak = max(peak, sum(active.values()))
    require(not any(active.values()), 'Incomplete reduction.')
    return peak, overlap


def profile(scan, workers):
    caller = get_ident()
    events = []
    original = weights._reader

    def timed(kind, operation):
        def wrapped(*args, **kwargs):
            label = 'helper' if get_ident() != caller else kind
            start, cpu = perf_counter_ns(), thread_time_ns()
            value = operation(*args, **kwargs)
            events.append((label, start, perf_counter_ns(), thread_time_ns()-cpu))
            return value
        return wrapped

    def reader(*args, **kwargs):
        return timed('read', original(*args, **kwargs))

    with patch.object(weights, '_piece_helpers', lambda _: workers), \
            patch.object(weights, '_reader', reader), \
            patch.object(weights._NumpyPieces, 'add', timed('caller', weights._NumpyPieces.add)), \
            patch.object(ThreadPoolExecutor, 'submit', timed('submit', ThreadPoolExecutor.submit)), \
            patch.object(Future, 'result', timed('wait', Future.result)):
        start, cpu = perf_counter_ns(), thread_time_ns()
        report = scan()
        elapsed, used = perf_counter_ns()-start, thread_time_ns()-cpu
    peak, overlap = concurrency(events)
    fields = ('read', 'caller', 'submit', 'wait', 'helper')
    times = {}
    for phase in fields:
        group = [(b-a, c) for k, a, b, c in events if k == phase]
        times[phase] = [sum(row[i] for row in group) for i in (0, 1)]
    times['other'] = [v-sum(times[k][i] for k in fields[:-1]) for i, v in enumerate((elapsed, used))]
    require(min(times['other']) >= 0, 'Overlapping caller bins.')
    jobs = sum(k == 'helper' for k, *_ in events)
    require(jobs == sum(k == 'submit' for k, *_ in events) == sum(k == 'wait' for k, *_ in events),
            'Incomplete job count.')
    return report, dict(helpers=workers, jobs=jobs, peak=peak, overlap_ns=overlap,
                        total_ns=[elapsed, used], phases_ns=times)


def main(base):
    _, left, right = tasks(base/'checkpoint-lineage-2026-12-29/outputs', base/'checkpoint-restart-2026-12-30')[0]
    a, b = (inside.Product(f.parent.name, f.parent) for f in (left, right))

    def scan():
        return weights.scan_weights(a, path=left.name, other=b, other_path=right.name, engine='numpy')

    expected = scan()
    counts = (0, 1, 3)
    for index, order in enumerate([counts, *permutations(counts)]):
        for n in order:
            result, row = profile(scan, n)
            require(result == expected, 'Changed full report.')
            print(json.dumps(dict(round=index, **row)), flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
