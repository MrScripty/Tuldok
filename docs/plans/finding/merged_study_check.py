"""Compare two trusted local inspections of the Lab snapshot. No build or database access."""
import json
from pathlib import Path
import sys


STUDIES = [('original', 9, 360, 'matched'), ('extensions', 6, 72, 'undeclared')]
SHARED = ('steps/shear-wave-v2-recorder', 'datasets/shear-wave-v2-train',
          'recipes/shear-grid', 'recipes/shear-grid-time')


def read(path):
    return json.loads(path.read_bytes())


def checked(folder, source):
    """Require one accepted run per original subject and compare its actual file with the public read."""
    runs = read(folder / 'runs.json')
    assert len(runs) == len({r['id'] for r in runs})
    for target in SHARED:
        run, = [r for r in runs if r['reference'] == target]
        assert run['state'] == 'succeeded' and not run['scratch'], target
    result = {}
    for study, files, rows, final in STUDIES:
        report = read(folder / (study + '.json'))
        assert report['state'] == 'matched' and report['plan']['counts']['build'] == 0
        assert report['coverage'] == {'validation': 'matched', 'final': final}
        assert report['receipt_check']['all_files_matched']
        assert report['receipt_check']['matched_observation_rows'] == rows
        assert len(report['files']) == len(report['count_checks']) == files
        assert sum(len(f['values']) for f in report['files']) == rows
        for f in report['files']:
            target, subject = f['target'], f['subject']
            assert f['producer'] == ('cited-run' if source else 'different-run')
            assert f['state'] == 'matched' and f['comparison'] == 'observations'
            run, = [r for r in runs if r['reference'] == target and r['subject'] == subject]
            assert run['state'] == 'succeeded' and not run['scratch']
            assert (run['id'], run['commit']) == (f['run'], f['commit'])
            path = Path(run['directory']) / 'output' / 'values.json'
            assert path == Path(f['path'])
            output = read(path)
            assert output['commit'] == run['commit'] and output['subject'] == subject
            assert 'benchmarks/' + output['benchmark'] == target and output['values'] == f['values']
            assert (target, subject) not in result
            result[target, subject] = f
        targets = {(f['target'], f['subject']) for f in report['files']}
        assert len(targets) == files
        for check in report['count_checks']:
            rule = check['recorded']
            key = 'benchmarks/' + rule['benchmark'], rule['subject']
            targets.remove(key)
            values = result[key]['values']
            selected = [row['value'] for row in values if row['metric'] == rule['metric']]
            count = sum(value > rule['above'] for value in selected)
            assert check['state'] == 'matched' and len(selected) == rule['cases'] and count == rule['count']
    assert len(result) == 15
    for target in {name for name, _ in result}:
        assert {s for t, s in result if t == target} == {'time', 'spatial', 'discrete'}
    return result


def compare(author, recipient):
    original = checked(author, True)
    rebuilt = checked(recipient, False)
    assert original.keys() == rebuilt.keys()
    assert not {f['run'] for f in original.values()}.intersection(f['run'] for f in rebuilt.values())
    for key, first in original.items():
        second = rebuilt[key]
        assert second['original']['run'] == first['run'] and second['original']['commit'] == first['commit']
        assert first['values'] == second['values'], key
    for study, *_ in STUDIES:
        path = study + '.json'
        left, right = read(author / path), read(recipient / path)
        assert left['receipt_check'] == right['receipt_check']
        assert left['count_checks'] == right['count_checks']
        print(study, left['receipt_check']['matched_observation_rows'], 'exact observations,',
              len(left['count_checks']), 'counts, zero jobs')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run with assertions enabled.')
    compare(*map(Path, sys.argv[1:]))
