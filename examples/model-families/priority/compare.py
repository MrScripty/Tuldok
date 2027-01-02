"""Verify each speed separately against the within-arm paired reader."""
import json
from pathlib import Path
import sys

from tuldok_project import v1


def compare(project, scores, pin, result, speed):
    priorities = ('order', 'close', 'far')
    gates = ('near', 'reverse')
    metrics = ['short', 'deep']+[p+'_'+g for p in priorities for g in gates]
    pairs = [(p+'_near', p+'_reverse') for p in priorities]
    pairs.extend((p+'_'+g, 'close_'+g) for p in ('order', 'far') for g in gates)
    pairs.append(('short', 'deep'))
    report = v1.compare_saved_seed_metrics(project, scores, 'priority', metrics, arms=['signal', 'clock'],
                                           case_subset=dict(prefix=speed+'-', count=2048),
                                           paired_change='within-arm', metric_pairs=pairs,
                                           expect_inventory=pin, reading_limit=786432)
    records = result['records']
    assert len(report['runs']) == len(records) == 24 and report['cases'] == 2048
    assert len(report['verified_inputs']['products']) == 48
    for row in report['runs']:
        m = records[str(row['seed'])]
        run = row['arms']['clock']['run_id']
        assert m['evaluation'] == run and m['fit'] == report['fit_inputs']['by_evaluation'][run]['run_id']
    for c, (before, after) in zip(report['paired_changes'], pairs, strict=True):
        assert (c['before'], c['after']) == (before, after)
        assert c['better'] == 'lower' and c['positive_means'] == 'improvement'
        gaps = [sum(p['costs'][before]-p['costs'][after] for p in records[str(s)]['panels'][speed])/2048
                for s in range(301, 325)]
        assert all(abs(a-b) < 1e-12 for a, b in zip(gaps, c['by_seed'], strict=True))
        assert abs(c['mean']-sum(gaps)/24) < 1e-12
    return report


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    project, scores, pin, report = sys.argv[1:]
    result = json.loads(Path(report).read_bytes())
    checked = {s: compare(Path(project), Path(scores), pin, result, s) for s in ('base', 'fast')}
    print(json.dumps(checked, allow_nan=False))
