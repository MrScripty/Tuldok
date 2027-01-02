"""Recalculate eighteen budget checks and cross-check the breakdown from saved counters."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path

from tuldok_project import work_budget

HERE = Path(__file__).parent
NS = 10**9


def load(name):
    return json.loads((HERE/name).read_bytes())


def seconds(source, steps, units):
    # Directly enumerate scheduled work, without using the observed phase counts.
    w = source['window']
    scale = Fraction(units, w['units']*NS)
    parts = {('compute', None): w['compute_ns']*scale, ('data_wait', None): w['data_wait_ns']*scale}
    remaining = w['elapsed_ns']-w['compute_ns']-w['data_wait_ns']
    for name, p in w.get('phases', {}).items():
        remaining -= p['elapsed_ns']
        times = sum((i+p.get('offset', 0)) % p['every'] == 0 for i in range(1, steps+1)
                    if i != steps or not p.get('skip_last'))
        parts['phase', name] = Fraction(times*p['elapsed_ns'], p['count']*NS)
    parts['other', None] = remaining*scale
    return parts


def check(label, pilots, observed, record):
    target = observed['window']
    result = work_budget._timing_errors(pilots, dict(seconds=observed['seconds'], work_report=observed))
    for name, value in result.items():
        if name in record:
            assert record[name] == value
    order = sorted(p['target_seconds'] for p in pilots)
    n = len(order)
    weights = Counter([order[(n-1)//2], order[n//2]])
    parts = []
    for p in pilots:
        clock = p['target_seconds']
        weight = Fraction(weights[clock], 2*order.count(clock))
        expected = seconds(p, target['steps'], target['units'])
        assert abs(float(sum(expected.values()))+p['outside_seconds']-clock) < 1e-9
        parts.append((weight, expected))
    readings = seconds(observed, target['steps'], target['units'])
    entries = result['window_breakdown']
    assert len(entries) == len(readings)
    for row in entries:
        key = (row['component'], row.get('phase'))
        estimate = sum(weight*values[key] for weight, values in parts)
        actual = readings.pop(key)
        assert abs(row['estimated_seconds']-float(estimate)) < 1e-9
        assert abs(row['observed_seconds']-float(actual)) < 1e-9
        assert abs(row['error_seconds']-float(estimate-actual)) < 1e-9
    total = sum(r['error_seconds'] for r in entries)
    assert abs(total-result['window_error_seconds']) < 1e-9
    assert abs(total+result['outside_error_seconds']-result['time_error_seconds']) < 1e-9
    return dict(check=label, observed=observed['run'], **result)


def reports():
    for label, file in [('G7', 'g7-verified.json'), ('G48', 'g49-inputs.json')]:
        report = load(file)
        for p, o in zip(report['runs'], report['verified'], strict=True):
            assert p['run'] == o['pilot']
            yield check(label, [p], o, o)
    for case in load('g9-calibration.json')['rounds']:
        for strategy, item in case['forecasts'].items():
            yield check(f"G9-{case['number']}-{strategy}", item['runs'], case['observed'], case['results'][strategy])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    rows = list(reports())
    assert len(rows) == 18
    for row in rows:
        print(json.dumps(row, allow_nan=False))
