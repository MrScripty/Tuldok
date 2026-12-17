"""Recreate the 27b39ac overlap study in a disposable clone at its protocol 376acf4."""
import csv
import json
from pathlib import Path
import sys

from tuldok_project import v1


def register(original, folder):
    expected = json.loads((original / 'project/benchmarks/overlap-audit.json').read_bytes())
    with (folder.parent / 'audit_study.py').open('xb') as output:
        output.write((original / 'audit_study.py').read_bytes())
    study = dict(description=expected['description'], cases=dict(count=1), summary=dict(statistics=['mean']),
                 subjects=[dict(name='controls', title='Correctly classified eights')],
                 metrics=[dict(id='share', title='Pairs sharing two or more neighbors', units='%', better='none')],
                 assessment=dict(objectives=[dict(title='At most 5% of control pairs share two or more neighbors',
                                                  subject='controls', metric='share', at_most=5)],
                                 tolerances=dict(share=dict(absolute=0, relative=0))))
    created = v1.script(folder, 'overlap-audit',
                        ['python', '-B', 'audit_study.py', '{inputs.archive}', '{inputs.counts}', '{output}/values.json'],
                        title='Do at most 5% of control pairs share two or more neighbors?', seconds=60,
                        inputs=dict(archive=('steps/data', 'archive'), counts=('steps/overlap', 'counts')),
                        outputs=dict(results='values.json'), sources=['audit_overlap.py', 'overlap-replay.json'],
                        study=study)
    assert created['target'] == 'benchmarks/overlap-audit'
    assert created['definition'] == expected == json.loads((folder / 'benchmarks/overlap-audit.json').read_bytes())
    with v1.Project(folder) as project:
        assert not project.call('runs')['runs']
        assert not project.call('build_requests')['requests']


def verify(original, folder):
    def row(project):
        with (project / 'results/overlap-audit.csv').open() as stream:
            record, = csv.DictReader(stream)
        return {k: v for k, v in record.items() if k not in ('produced', 'commit')}

    assert row(original / 'project') == row(folder)
    saved = (original / 'audit-replay.json').read_text()
    with v1.Project(folder) as project:
        try:
            project.resume(saved)
        except v1.Error as error:
            assert error.code == 'stale', error
        else:
            raise AssertionError('A reformatted definition cannot use the earlier receipt')
        receipt = project.evidence(['benchmarks/overlap-audit'])
        key = 'benchmarks/overlap-audit#controls'
        assert receipt['runs'][key]['files'] == json.loads(saved)['runs'][key]['files']
        checked = project.resume(receipt)
        assert checked['state'] == 'matched' and checked['plan']['counts']['build'] == 0
        report, = checked['assessments']
        assert report['reproduction'] == 'matched' and report['statistics'] == ['mean']
        rule, = report['objectives']
        assert rule['status'] == 'missed' and rule['examples'][0]['value'] == 4400 / 300
        print(receipt['runs'][key], row(folder)['producer'])


if __name__ == '__main__':
    action, original, folder = sys.argv[1:]
    {'register': register, 'verify': verify}[action](Path(original).resolve(), Path(folder).resolve())
