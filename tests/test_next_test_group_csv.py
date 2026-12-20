"""Use the exact original, scoped Git CSV inputs rather than duplicate group lists."""
import json
import os
import subprocess
import sys
import unittest

from test_next_test_group_membership import APP
import test_next_test_group_membership as members
from tuldok_project import decision_rule, group_membership


class GroupCsvTests(unittest.TestCase):
    def setUp(self):
        fixture = members.GroupMembershipTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.fixture = fixture
        self.root, self.project, self.rule = fixture.root, fixture.project, fixture.rule
        self.git, self.commit = fixture.git, fixture.fixture.commit
        self.calibration, self.evaluation = 'data/calibration.csv', 'data/evaluation.csv'
        self.manifest_json = json.loads((self.project / 'tuldok.json').read_text())
        self.candidate = b'person_id,score\r\n"team:1","note,first"\r\nteam:1,second\r\nteam:3,third\r\n'
        self.control = b'person_id,score\r\nteam:1,first\r\nteam:2,second\r\n'
        self.root_manifest()
        self.csv(self.calibration, self.control)
        self.csv(self.evaluation, self.candidate)
        self.revision = self.commit()

    def root_manifest(self, *, code_root='../..', **extra):
        self.fixture.write('tuldok.json', self.manifest_json | {
            'code_root': code_root, 'code_paths': [self.calibration, self.evaluation]} | extra)

    def csv(self, path, data):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_bytes(data)

    def cli(self, revision=None, *, calibration=None, evaluation=None, column='person_id',
            namespace='same-registry', extra=(), env=None):
        proc = subprocess.run([sys.executable, '-B', '-m', 'tuldok_project.decision_rule',
                               str(self.project), str(self.rule), '--group-csv', revision or self.revision,
                               calibration or self.calibration, evaluation or self.evaluation,
                               column, namespace, *extra], cwd=APP, capture_output=True, env=env, check=False)
        self.assertEqual(proc.stderr, b'')
        text = proc.stdout.decode('utf-8')
        return proc.returncode, json.loads(text), text

    def refusal(self, reason, revision=None, **kwds):
        code, body, _ = self.cli(revision, **kwds)
        self.assertEqual(code, 1)
        self.assertEqual(body, {'error': {'code': 'group-membership-refused', 'reason': reason}})

    def test_dirty_stale_sidecar_ignored_and_exact_csv_citations(self):
        self.assertEqual(self.fixture.cli()[1]['group_membership']['overlap_groups'], 0)
        self.assertEqual(self.fixture.cli(revision=self.revision)[1]['group_membership']['overlap_groups'], 0)
        self.csv(self.evaluation, b'person_id,score\nteam:9,fresh working file\n')
        before = self.git('status', '--porcelain')
        code, body, text = self.cli()
        self.assertEqual(code, 1)
        self.assertEqual(body['issues'], [{'field': '/sampling', 'kind': 'group-overlap'}])
        self.assertEqual(body['state'], 'conflicting')
        self.assertFalse(body['scientific_verification'])
        self.assertNotIn('team:1', text)
        groups = body['group_membership']
        self.assertEqual(groups['state'], 'overlap')
        self.assertEqual(groups['overlap_groups'], 1)
        self.assertEqual(groups['coverage'], 'supplied-rows-only')
        self.assertEqual(groups['code_root'], '.')
        self.assertEqual(groups['group_column'], 'person_id')
        self.assertEqual(groups['source_format'], 'csv')
        self.assertEqual(groups['revision'], self.revision)
        for key, path, rows in [('calibration', self.calibration, 2), ('evaluation', self.evaluation, 3)]:
            self.assertEqual(groups[key], dict(path=path, groups=2, rows=rows,
                                              blob=self.git('rev-parse', f'{self.revision}:{path}')))
        self.assertEqual(self.git('status', '--porcelain'), before)

        code, body, _ = self.cli(self.commit())
        self.assertEqual(code, 0)
        updated = body['group_membership']
        self.assertEqual(updated['state'], 'disjoint-in-supplied-inputs')
        self.assertEqual(updated['overlap_groups'], 0)
        self.assertNotEqual(updated['evaluation']['blob'], groups['evaluation']['blob'])
        self.assertIn('No verification', updated['notice'])

    def test_cross_project_and_no_exact_external_permission(self):
        sibling = 'nested/sibling/data/secret.csv'
        self.csv(sibling, self.candidate)
        self.root_manifest(code_paths=['data', 'nested/sibling/data'])
        revision = self.commit()
        self.refusal('external-source-not-listed', revision)
        self.refusal('external-source-not-listed', revision, evaluation=sibling)
        self.root_manifest()
        revision = self.commit()
        self.refusal('external-source-not-listed', revision, evaluation=sibling)
        self.fixture.write('tuldok.json', self.manifest_json | {'code_root': '../..'})
        no_list = self.commit()
        self.refusal('external-source-not-listed', no_list)
        self.refusal('external-source-not-listed', no_list, evaluation=sibling)
        self.root_manifest(code_root='../../..')
        self.refusal('invalid-code-root', self.commit())
        self.root_manifest(code_root='link/../data')
        self.refusal('invalid-code-root', self.commit())
        for path in ('../data/evaluation.csv', '/data/evaluation.csv', 'data\\evaluation.csv',
                     'data//evaluation.csv', './data/evaluation.csv'):
            with self.subTest(path=path):
                self.refusal('invalid-path', evaluation=path)
        self.refusal('distinct-paths-required', evaluation=self.calibration)

    def test_in_project_default_root_and_committed_regular_only(self):
        self.fixture.write('tuldok.json', self.manifest_json)
        for path, raw in ((self.calibration, self.control), (self.evaluation, self.candidate)):
            self.csv(f'nested/study/{path}', raw)
        in_project = self.commit()
        _, body, _ = self.cli(in_project)
        fields = body['group_membership']
        self.assertEqual(fields['code_root'], 'nested/study')
        self.assertEqual(fields['evaluation']['blob'],
                         self.git('rev-parse', f'{in_project}:nested/study/{self.evaluation}'))
        self.fixture.write('tuldok.json', self.manifest_json | {'code_paths': ['data/calibration.csv']})
        self.refusal('source-outside-code-paths', self.commit())
        if hasattr(os, 'symlink') and sys.platform != 'win32':
            p = self.project / self.evaluation
            p.unlink()
            p.symlink_to('calibration.csv')
            self.fixture.write('tuldok.json', self.manifest_json)
            self.refusal('missing-regular-file', self.commit())
            p.unlink()
            (self.project / 'data').rename(self.project / 'mirror')
            (self.project / 'data').symlink_to('mirror', target_is_directory=True)
            self.refusal('missing-regular-file', self.commit())

    def test_strict_inputs_and_file_boundary(self):
        for value, reason in [
                (b'person_id,person_id\nfirst,second\n', 'invalid-csv-header'),
                (b'person_id,score,score\nfirst,1,2\n', 'invalid-csv-header'),
                ((('person_id,' + ','.join(f'c{i}' for i in range(group_membership.CSV_COLUMN_LIMIT))
                   + '\n').encode()), 'invalid-csv-header'),
                (b'person_id,\nfirst,2\n', 'invalid-csv-header'),
                (b'Person_id,score\nfirst,2\n', 'group-column-not-found'),
                (b'person_id,score\n', 'empty-csv'),
                (b'person_id,score\nfirst\n', 'invalid-csv-row'),
                (b'person_id,score\nfirst,2,3\n', 'invalid-csv-row'),
                (b'person_id,score\n,2\n', 'invalid-csv-row'),
                (b'person_id,score\nfirst ,2\n', 'invalid-csv-row'),
                (b'person_id,score\nfirst,unquoted\x00\n', 'invalid-csv'),
                (b'person_id,score\nfirst,"unfinished\n', 'invalid-csv'),
                (b'person_id,score\nfirst,\xff\n', 'invalid-csv'),
                (b'person_id\n' + b'a\n' * (group_membership.CSV_ROW_LIMIT + 1), 'too-many-csv-rows'),
                (('person_id\n' + ''.join(f'g:{n}\n' for n in range(group_membership.GROUP_LIMIT + 1))).encode(),
                 'invalid-group-list'),
                (b'person_id,score\n' + b'first,x\n' * (group_membership.LIMIT // 8), 'too-large')]:
            with self.subTest(reason=reason):
                self.csv(self.evaluation, value)
                self.refusal(reason, self.commit())

        # Exact byte boundary is allowed; a UTF-8 multiline quoted field and rows remain valid.
        prefix = b'person_id,score\n' + b'first,"new\nline"\n'
        body = b'other,' + b'x' * 124 + b'\n'
        full, leftover = divmod(group_membership.LIMIT - len(prefix), len(body))
        final = prefix + body * (full - 1) + body[:-1] + b'y' * leftover + b'\n'
        self.assertEqual(len(final), group_membership.LIMIT)
        self.csv(self.evaluation, final)
        status, report, _ = self.cli(self.commit())
        self.assertEqual(status, 0)
        self.assertEqual(report['group_membership']['evaluation']['rows'], full + 1)
        self.refusal('explicit-csv-column-and-namespace-required', namespace=' ')
        with self.assertRaisesRegex(group_membership.Refused, 'explicit-csv-column-and-namespace-required'):
            decision_rule.read(self.project, str(self.rule),
                               csv_membership=[self.revision, self.calibration, self.evaluation, None, None])

    def test_only_readonly_git_with_explicit_bounds(self):
        guard = """
import runpy
import socket
import subprocess
import sys
from importlib.abc import MetaPathFinder

class NoDriver(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        assert not fullname.startswith(('psycopg', 'tuldok_project.store',
                                        'tuldok_project.builds', 'tuldok_project.service'))
sys.meta_path.insert(0, NoDriver())

def forbidden(*args, **kwargs):
    raise AssertionError('no network access')
socket.socket.connect = forbidden
socket.create_connection = forbidden

popen = subprocess.Popen
def local_git(command, *args, **kwargs):
    assert command[:2] == ['git', '-C']
    assert command[3] in {'rev-parse', 'cat-file', 'ls-tree'}, command
    assert kwargs['env']['GIT_NO_LAZY_FETCH'] == '1'
    assert not kwargs.get('shell')
    return popen(command, *args, **kwargs)
subprocess.Popen = local_git
runpy.run_module('tuldok_project.decision_rule', run_name='__main__')
"""
        command = [sys.executable, '-B', '-c', guard, str(self.project), str(self.rule),
                   '--group-csv', self.revision, self.calibration, self.evaluation,
                   'person_id', 'same-registry']
        checked = subprocess.run(command, cwd=APP, capture_output=True, check=False)
        self.assertEqual(checked.stderr, b'')
        self.assertEqual(checked.returncode, 1)
        self.assertEqual(json.loads(checked.stdout)['group_membership']['overlap_groups'], 1)

    def test_same_revision_comparison_binding_and_ascii_safe_output(self):
        self.fixture.declaration['endpoint'].update(metric='cost', units='ms/output')
        self.rule.write_text(json.dumps(self.fixture.declaration))
        saved = self.root / 'saved.json'
        saved.write_text(json.dumps(self.fixture.fixture.compare(self.revision)))
        result = self.cli(extra=['--comparison', str(saved)])[1]
        self.assertEqual(result['group_membership']['revision'], result['comparison_evidence']['revision'])
        self.project = self.project.rename(self.project.with_name('étude'))
        new = self.commit()
        code, body, _ = self.cli(new, extra=['--comparison', str(saved)])
        self.assertEqual((code, body), (1, {'error': {'code': 'next-test-refused'}}))
        status, result, raw = self.cli(new, env={**os.environ, 'PYTHONIOENCODING': 'ascii:strict'})
        self.assertEqual(status, 1)
        self.assertEqual(result['group_membership']['project_path'], 'nested/étude')
        self.assertTrue(raw.isascii())
