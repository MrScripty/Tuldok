"""Exploratory sensitivity of reverse versus near. Use a verified F25 report."""
from itertools import combinations
import json
from pathlib import Path
from statistics import mean, median
import sys


def sensitivity(records):
    keys = sorted(records, key=int)
    if keys != [str(i) for i in range(301, 325)]:
        raise ValueError('Expected 24 fitted countdown models.')
    changes = {}
    for key in keys:
        panels = records[key]['panels']
        if sorted(panels) != [str(i) for i in range(720401, 720405)]:
            raise ValueError('Incomplete panel.')
        rows = [panel['gains'] for panel in panels.values()]
        changes[key] = mean(r['reverse_full']-r['near_full'] for r in rows)

    def omitted(skip):
        return mean(value for key, value in changes.items() if key not in skip)

    pairs = [(omitted(pair), pair) for pair in combinations(keys, 2)]
    worst, ids = min(pairs)
    return dict(mean=mean(changes.values()), median=median(changes.values()),
                better=sum(x > 0 for x in changes.values()), worse=sum(x < 0 for x in changes.values()),
                minimum_single=min(omitted([k]) for k in keys),
                pairs=len(pairs), negative_pairs=sum(value < 0 for value, _ in pairs),
                minimum_pair=worst, omitted=ids, by_fit=changes)


if __name__ == '__main__':
    result = sensitivity(json.loads(Path(sys.argv[1]).read_bytes())['records'])
    print(json.dumps(result, allow_nan=False, indent=2))
