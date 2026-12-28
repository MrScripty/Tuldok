"""Cross-check all current observations using NumPy float64 and direct paired arithmetic."""
import json
from pathlib import Path
import statistics
import sys

import numpy as np
from tuldok_project import v1


def verify(root, candidate):
    project = root / 'project'
    design = json.loads((root / 'design.json').read_bytes())
    report = v1.matrix(project, design, report=True, finalist=candidate)
    with v1.Project(project) as client:
        products = client.call('products')['products']
    paths = {p['run_id']: Path(p['directory']) for p in products}
    data, = [paths[p['run_id']] for p in products if p['reference'] == 'datasets/curves']
    validation = report['validation']
    assert validation['complete'] and report['complete']
    assert all(validation['fits'][key] == fit for key, fit in report['fits'].items())
    assert candidate == min(validation['comparisons'],
                            key=lambda arm: validation['comparisons'][arm]['estimate']['candidate'])
    assert len(validation['fits']) == 12 and len(report['fits']) == 8
    with np.load(data / 'train.npz') as sample:
        seen = {row.tobytes() for row in sample['x']}
        assert len(seen) == 1024
    checks = {}
    for split, stage in [('validation', validation), ('test', report)]:
        with np.load(data / (split + '.npz')) as sample:
            features = {row.tobytes() for row in sample['x']}
            assert len(features) == 128 and not features.intersection(seen)
            seen.update(features)
            x, y = sample['x'].astype(float), sample['y'].astype(float)
        worst, means = 0.0, {}
        for name, fit in stage['fits'].items():
            with np.load(paths[fit['run']] / 'model.npz') as p:
                h = x @ p['0.weight'].T + p['0.bias']
                act = np.tanh(h) if str(p['activation']) == 'tanh' else np.maximum(h, 0)
                errors = abs((act @ p['2.weight'].T + p['2.bias']).ravel() - y)
                cost = 38912 if '-wide-' in name else 19456
                assert int(p['counted']) == cost and (fit['window']['steps'] + 2) * cost == 1245184
            doc = json.loads((paths[stage['runs'][name]] / 'results.json').read_bytes())
            rows = {row['case']: row['value'] for row in doc['values']}
            recorded = [rows[f'{split}-{i}'] for i in range(128)]
            np.testing.assert_allclose(recorded, errors, atol=1e-5, rtol=0)
            worst = max(worst, float(np.max(abs(recorded - errors))))
            means[name] = statistics.mean(recorded)
        for arm, comparison in stage['comparisons'].items():
            deltas = {s: means[f'curves-{arm}-s{s}'] - means[f'curves-base-s{s}'] for s in [3, 7, 11, 19]}
            assert abs(statistics.mean(deltas.values()) - comparison['estimate']['difference']) <= 1e-12
            omissions = comparison['seed_sensitivity']['omissions']
            assert [r['seed'] for r in omissions] == list(deltas)
            for row in omissions:
                assert abs(deltas[row['seed']] - row['difference']) <= 1e-12
                others = [v for s, v in deltas.items() if s != row['seed']]
                assert abs(sum(others) / len(others) - row['remaining_mean']) <= 1e-12
        checks[split] = dict(rows=len(means) * 128, max_absolute_error=worst)
    return checks


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions for this verification.')
    print(json.dumps(verify(Path(sys.argv[1]), sys.argv[2]), indent=2))
