"""Recalculate G52 time estimates from the retained point-in-time readings."""
import json
import math
from pathlib import Path
from statistics import median


def main():
    data = json.loads(Path(__file__).with_name('g52-readings.json').read_bytes())
    pilot = median((r['last'] - r['first']) / 47 for r in data['pilots'])
    for fit in data['fits']:
        total = fit['total']
        print(fit['label'], fit['run'])
        assert len(fit['readings']) == 3
        for quarter, row in enumerate(fit['readings'], 1):
            step = row['step']
            assert 4 * step // total == quarter
            remaining = total - step
            actual = fit['last'] - row['time']
            recent = remaining * (row['time'] - row['start']) / min(step - 1, 24)
            average = remaining * (row['time'] - fit['first']) / (step - 1)
            assert math.isclose(row['recent'], recent, rel_tol=1e-12)
            if fit['label'] == 'second':
                assert math.isclose(row['average'], average, rel_tol=1e-12)
            estimates = [recent, average]
            if fit['label'] == 'replay':
                estimates.append(pilot * remaining)
            print(step, f'{actual:.3f} s', *(f'{t:.3f} ({t / actual - 1:+.2%})' for t in estimates))


if __name__ == '__main__':
    main()
