"""Reduce two paired steering replays without loading the training stack."""
import json
import math
from pathlib import Path
from statistics import median
import sys

METHODS = ('near', 'reverse', 'assigned', 'arrival', 'short', 'deep')
SEEDS = range(401, 425)
PANELS = range(720901, 720905)
BUDGETS = (1, 10, 100)


def orders(panel, reverse):
    # Williams design for six methods. Rotate labels across panels.
    for step in range(6):
        row = [METHODS[(panel+step+i) % 6] for i in (0, 1, 5, 2, 4, 3)]
        yield row[::-1] if reverse else row


def required(calibration, assigned, baseline):
    """Times in half-nanoseconds. Exactly 5% slower is within budget."""
    headroom = 21*baseline - 20*assigned
    return None if headroom <= 0 else (20*calibration+headroom-1)//headroom


def twice(rows, index):
    values = [pair[index] for pair in rows]
    assert len(values) == 6 and all(type(v) is int and v > 0 for v in values)
    return int(2*median(values))


def reduce_pass(record, reverse):
    panels = record['panels']
    keys = [(k, n) for k in SEEDS for n in PANELS]
    assert [(p['seed'], p['panel']) for p in panels] == (keys[::-1] if reverse else keys)
    for p in panels:
        assert [list(row) for row in p['times']] == list(orders(p['panel'], reverse))
        assert len({tuple(p['sizes'][k]) for k in METHODS[:4]}) == 1
    report = {}
    for i, name in enumerate(('elapsed', 'thread')):
        setup = twice(record['calibration'], i)
        total = {k: sum(twice([r[k] for r in p['times']], i) for p in panels) for k in METHODS}
        limits = {k: required(setup, total['assigned'], total[k]) for k in METHODS[:2]}
        ratios = {k: [(setup+n*total['assigned'])/(n*total[k]) for n in BUDGETS] for k in METHODS[:2]}
        report[name] = dict(calibration_ms=setup/2e6, block_ms={k: v/2e6 for k, v in total.items()},
                            blocks=limits, ratios=ratios)
    return report


def combine(study, replay):
    assert study['copy'] == 'study' and replay['copy'] == 'replay'
    assert study['torch'] == replay['torch']
    assert study['counts'] == replay['counts'] and study['chosen'] == replay['chosen']
    assert set(study['counts']) == set(map(str, SEEDS))
    ranked = sorted(SEEDS, key=lambda k: (-study['counts'][str(k)], k))
    assert study['chosen'] == ranked[:8]
    assert len({run for r in (study, replay) for triple in r['runs'].values() for run in triple}) == 144
    passes = [reduce_pass(r, i) for i, r in enumerate((study, replay))]
    for a, b in zip(study['panels'], reversed(replay['panels']), strict=True):
        assert all(a[k] == b[k] for k in ('seed', 'panel', 'digest', 'cost', 'sizes'))
        fixed = 'reverse' if a['seed'] in study['chosen'] else 'near'
        assert a['cost']['assigned'] == a['cost'][fixed]
    costs = {k: math.fsum(p['cost'][k] for p in study['panels'])/96 for k in METHODS}
    thresholds = {}
    for k in METHODS[:2]:
        limits = [clock['blocks'][k] for r in passes for clock in r.values()]
        thresholds[k] = None if None in limits or costs['assigned'] >= costs[k] else max(limits)
    return dict(mean_cost=costs, passes=passes, required_blocks=thresholds)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for verification.')
    a, b = [json.loads(Path(path).read_bytes()) for path in sys.argv[1:]]
    print(json.dumps(combine(a, b), allow_nan=False, indent=2))
