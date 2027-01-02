"""Reprice every two-panel deep schedule from measured whole batches."""
from itertools import combinations
import json
from math import fsum
from pathlib import Path
import sys

from routing_clock import PANELS, SEEDS, combine, twice


def compare(panels, deep, omit):
    def totals(mixed):
        cost, calls, rows = [], 0, 0
        elapsed, thread = 0, 0
        for p in panels:
            if p['seed'] == omit:
                continue
            name = ('deep' if p['panel'] in deep else 'short') if mixed else 'assigned'
            times = [row[name] for row in p['times']]
            elapsed += twice(times, 0)
            thread += twice(times, 1)
            calls += len(p['sizes'][name])
            rows += sum(p['sizes'][name])
            cost.append(p['cost'][name])
        return dict(cost=fsum(cost)/len(cost), elapsed=elapsed, thread=thread, calls=calls, rows=rows)

    fixed, mix = totals(False), totals(True)
    return {k: 100*(1-mix[k]/fixed[k]) for k in fixed}


def bounds(rows):
    return {k: [min(r[k] for r in rows), max(r[k] for r in rows)] for k in rows[0]}


def mixture(first, second):
    combine(first, second)
    all_fits, omissions = [], []
    for record in (first, second):
        for deep in combinations(PANELS, 2):
            panels = record['panels']
            all_fits.append(compare(panels, deep, None))
            omissions.extend(compare(panels, deep, k) for k in SEEDS)
    return dict(percent_saved=bounds(all_fits), omit_one=bounds(omissions))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for verification.')
    a, b = [json.loads(Path(path).read_bytes()) for path in sys.argv[1:]]
    print(json.dumps(mixture(a, b), allow_nan=False, indent=2))
