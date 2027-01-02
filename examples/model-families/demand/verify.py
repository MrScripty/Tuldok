"""Independent checks on recorded choices, trips and fit identities."""
import json
from math import fsum
from pathlib import Path
import sys

import numpy as np
from tuldok_project import v1

from assign import rows, assign
from demand_stats import summarize

PAIRS = [('order_near', 'close_near'), ('order_reverse', 'close_reverse')]
METRICS = [metric for pair in PAIRS for metric in pair]


def audit_demand(scores, frozen):
    for key, producer in frozen['producers'].items():
        with np.load(scores/producer['evaluation']/'episodes.npz', allow_pickle=False) as trace:
            count = 0
            for number in range(720801, 720805):
                offer, gap, flags = [trace[f'{number}-{k}'] for k in ('offer', 'gap', 'replaced')]
                expected = np.zeros(512)
                for tick in range(8):
                    asking = np.flatnonzero((offer == tick) & (gap < -.00075))
                    other = np.sum((offer == tick) & (gap > 0) & (gap <= .00075))
                    closest = asking[np.argsort(-gap[asking], kind='stable')]
                    expected[np.setdiff1d(closest[:other], asking[:other])] = 1
                np.testing.assert_array_equal(expected, flags)
                count += int(expected.sum())
            assert count == frozen['counts'][key]


def check(project, scores, frozen, pin):
    records, runs = {}, {}
    for seed, producer, values in rows(scores, 'transfer', pin):
        earlier = frozen['producers'][str(seed)]
        assert all(earlier[k] == producer[k] for k in ('fit', 'weights'))
        assert earlier['evaluation'] != producer['evaluation']
        runs[seed] = producer['evaluation']
        costs = {(r['metric'], r['case']): r['value'] for r in values}
        assert len(costs) == len(values) == 8*2048
        panels = records[seed] = []
        with np.load(scores/runs[seed]/'episodes.npz', allow_pickle=False) as trace:
            for number in range(720901, 720905):
                prefix = str(number)+'-'
                totals = {}
                for key in METRICS:
                    cost = trace[prefix+key+'_cost']
                    np.testing.assert_array_equal(cost, [costs[key, prefix+str(i)] for i in range(512)])
                    np.testing.assert_array_equal(trace[prefix+key+'_batches'], trace[prefix+'order_near_batches'])
                    chosen = trace[prefix+key+'_extended']
                    np.testing.assert_array_equal(cost, np.where(chosen, trace[prefix+'deep_cost'],
                                                                 trace[prefix+'short_cost']))
                    totals[key] = fsum(cost)
                panels.append(totals)
    report = v1.compare_saved_seed_metrics(project, scores, 'transfer', METRICS, arms=['signal', 'clock'],
                                           paired_change='within-arm', metric_pairs=PAIRS,
                                           expect_inventory=pin, reading_limit=393216)
    assert len(report['runs']) == 24 and report['cases'] == 2048
    for (before, after), change in zip(PAIRS, report['paired_changes'], strict=True):
        assert (change['before'], change['after'], change['better']) == (before, after, 'lower')
        for row, gap in zip(report['runs'], change['by_seed'], strict=True):
            k = row['seed']
            assert row['arms']['clock']['run_id'] == runs[k]
            assert abs(fsum(p[before]-p[after] for p in records[k])/2048-gap) < 1e-12
    return dict(runs=runs, panels=records, summary=summarize(records, frozen['reverse']))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for verification.')
    project, calibration, decision, scores, pin = sys.argv[1:]
    frozen = json.loads(Path(decision).read_bytes())
    assert json.loads(json.dumps(assign(Path(calibration), frozen['inventory']))) == frozen
    audit_demand(Path(calibration), frozen)
    print(json.dumps(check(Path(project), Path(scores), frozen, pin), allow_nan=False, sort_keys=True))
