"""Check every B62 timeline against raw forecast errors on the same two futures."""
import csv
from itertools import permutations
import json
from pathlib import Path
import sys

import numpy as np

from tuldok_project import v1

SEEDS = (71, 83, 97, 109, 127, 139)
LEVELS = ['0', '8', '32', '64', '128', '256', '512', '687']


def arrays(export, folder):
    with np.load(export/folder/'errors.npz') as data:
        assert list(map(str, data['steps'])) == LEVELS
        assert data['widths'][1] == 'sharp' and data['sources'][3] == 'forecast'
        assert data['targets'].tolist() == ['field', 'raw']
        np.testing.assert_array_equal(data['ids'], np.arange(5000000, 5000064))
        return data['errors'][:, 1, :, 3]


def compare(study, destination):
    export = study/'outputs'
    products = json.loads((export/'products.json').read_bytes())['products']
    runs = {p['subject']: p['run_id'] for p in products if p['reference'] == 'benchmarks/test'}
    rows = []
    for view in ('jepa', 'center'):
        for student, teacher in permutations(SEEDS, 2):
            candidate, baseline = (f'{view}-s{student}-t{seed}' for seed in (teacher, student))
            report = v1.compare_saved_cases(study/'workspace/project', export, 'test', candidate, baseline,
                                            'field_forecast', also=['raw_forecast'], trace_over=['update', *LEVELS],
                                            limit=128)
            assert [report[k]['run_id'] for k in ('candidate', 'baseline')] == [runs[candidate], runs[baseline]]
            current, control = (arrays(export, runs[name]) for name in (candidate, baseline))
            delta = current-control
            for t, metric in enumerate(report['metrics']):
                assert len(metric['rows']) == metric['pairs'] == 128
                for i, row in enumerate(metric['levels']):
                    assert row['level'] == LEVELS[i]
                    assert row['regressed'] == int((delta[i, t] > 0).sum())
                    assert row['improved'] == int((delta[i, t] < 0).sum())
                    assert row['tied'] == int((delta[i, t] == 0).sum())
                    assert row['persistent'] == int((delta[i:, t] > 0).all(axis=0).sum())
                for rank, k in enumerate(np.argsort(-delta[-1, t].ravel(), kind='stable')):
                    row = metric['rows'][rank]
                    scene, future = divmod(int(k), 2)
                    assert row['case'] == f'scene-{5000000+scene}'
                    assert row['group'] == ('future=continue', 'future=turn')[future]
                    for key, values in [('candidate', current), ('baseline', control), ('difference', delta)]:
                        assert [x[key] for x in row['trace']] == values[:, t, scene, future].tolist()
            rows.append([view, student, teacher, *(m['levels'][4]['persistent'] for m in report['metrics'])])
    with destination.open('x', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['teacher_view', 'student', 'teacher', 'density', 'edge_strength'])
        writer.writerows(rows)


if __name__ == '__main__':
    compare(*map(Path, sys.argv[1:]))
