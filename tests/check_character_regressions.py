"""Compare the two-seed image pilot's matrix and pinned reads with independent raw file rankings."""
import json
from pathlib import Path
import sys

from tuldok_project import v1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_panel(client, root, paths, split):
    benchmark = 'chars-' + ('final' if split == 'test' else 'validation')
    options = {'finalist': 'gate'} if split == 'test' else {}
    report = client.call('matrix_report', benchmark=benchmark, design_text=(root / 'design.json').read_text(), **options)
    require(report['complete'] and report['metric'] == 'energy' and report['seeds'] == [17, 29], 'Wrong pilot.')
    raw = {}
    for subject, run in report['runs'].items():
        data = json.loads((paths[run] / 'results.json').read_bytes())
        require((data['subject'], data['benchmark']) == (subject, benchmark), 'Unexpected producer.')
        raw[subject] = {r['case']: r['value'] for r in data['values'] if r['metric'] == 'energy'}
        require(set(raw[subject]) == {f'{split}-{i}' for i in range(10)}, 'Incomplete panel.')
    pairs = [(f'chars-add-s{s}', f'chars-gate-s{s}') for s in (17, 29)]
    deltas = {case: [raw[b][case] - raw[a][case] for a, b in pairs] for case in raw['chars-add-s17']}
    worse = sorted((case for case, ds in deltas.items() if sum(ds) > 0), key=lambda k: (-sum(deltas[k]), k))
    changes = report['regressions']['gate']
    require(changes['worse'] == len(worse) and changes['cases'] == 10, 'Wrong regression count.')
    checked = []
    for case, example in zip(worse[:5], changes['examples'], strict=True):
        require(example == dict(case=case, paired_differences=deltas[case], difference=sum(deltas[case]) / 2,
                                groups=[''], group_count=1), 'Incorrect ranking or measurement key.')
        for (a, b), pair in zip(pairs, report['comparisons']['gate']['pairs'], strict=True):
            control, candidate = pair['baseline'], pair['candidate']
            result = client.call('inspect_cases', benchmark=benchmark, metric='energy', case=case,
                                 case_group=example['groups'][0], subject=candidate['subject'], run=candidate['run'],
                                 baseline=control['subject'], baseline_run=control['run'])
            row, = result['rows']
            require((row['case'], row['group'], row['baseline'], row['value']) == (case, '', raw[a][case], raw[b][case]),
                    'Pinned scores changed.')
            runs = [side['lineage'][0]['run'] for side in (result['comparison'], result)]
            require(runs == [report['runs'][a], report['runs'][b]], 'Wrong producers.')
            checked.append(dict(case=case, runs=runs, baseline=row['baseline'], candidate=row['value']))
    return dict(worse=worse, checked=checked)


def check(root):
    with v1.Project(root / 'project') as client:
        runs = client.call('runs')
        paths = {p['run_id']: Path(p['directory']) for p in client.call('products')['products']}
        result = {s: check_panel(client, root, paths, s) for s in ('validation', 'test')}
        require(runs == client.call('runs'), 'Run history changed.')
        require(all(panel['checked'] for panel in result.values()), 'Expected regressions in both pilot panels.')
        return dict(runs=len(runs['runs']), panels=result)


if __name__ == '__main__':
    print(json.dumps(check(Path(sys.argv[1])), indent=2, allow_nan=False))
