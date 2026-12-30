"""Compare every followed W66 reading with an independent ranking of the exported values."""
from collections import Counter
import json
from pathlib import Path
import sys

from tuldok_project import v1


def check(project, export):
    spec = json.loads((project/'benchmarks/test.json').read_bytes())
    metrics = [m['id'] for m in spec['metrics']]
    assert len(metrics) == 8 and all(m['better'] == 'lower' for m in spec['metrics'])
    rest = [m for m in metrics if m != 'sharp_field']
    products = json.loads((export/'products.json').read_bytes())['products']
    runs = {p['subject']: p['run_id'] for p in products if p['reference'] == 'benchmarks/test'}
    assert len(runs) == 72
    checked, overlap = 0, Counter()
    for name, run in runs.items():
        data = json.loads((export/run/'results.json').read_bytes())
        assert data['subject'] == name
        rankings = {}
        for metric in metrics:
            ordered = sorted((-r['value'], r['case'], 'future='+r['group']['future'])
                             for r in data['values'] if r['metric'] == metric)
            rankings[metric] = {(c, g): (i, -v) for i, (v, c, g) in enumerate(ordered, 1)}
            assert len(ordered) == len(rankings[metric]) == 128
            assert {g for c, g in rankings[metric]} == {'future=turn', 'future=continue'}
        for offset in range(0, 128, 10):
            page = v1.case_readings(project, 'test', name, 'sharp_field', follow=True, show_metrics=rest, offset=offset)
            assert page['total'] == 128 and page['lineage'][0]['run'] == run, (name, page.get('reason'))
            ids = [(r['case'], r['group']) for r in page['rows']]
            assert ids == list(rankings['sharp_field'])[offset:offset+10]
            for row in page['rows']:
                readings = {'sharp_field': row, **row['readings']}
                assert set(readings) == set(metrics)
                for key, cell in readings.items():
                    expected = rankings[key][row['case'], row['group']]
                    assert cell['total'] == 128 and (cell['position'], cell['value']) == expected
                    checked += 1
            if not offset:
                overlap[sum(r['readings']['sharp_raw']['position'] <= 5 for r in page['rows'][:5])] += 1
    assert checked == 73728
    print(checked, 'readings. Shared top-five cases per fit', sorted(overlap.items()))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    check(*map(Path, sys.argv[1:]))
