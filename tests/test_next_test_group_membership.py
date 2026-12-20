"""One scoped check of declared membership at a pinned local Git revision."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from test_next_test_decision_rule import valid
import test_tuldok_project_saved_comparison as saved_tests
from tuldok_project import decision_rule, group_membership

APP = Path(__file__).resolve().parents[1]


class GroupMembershipTests(unittest.TestCase):
    def setUp(self):
        self.fixture = saved_tests.SavedComparisonTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.git = self.fixture.git
        self.root, self.project = self.fixture.repository, self.fixture.project
        self.rule = self.root / 'rule.json'
        self.declaration = valid()
        self.rule.write_text(json.dumps(self.declaration))
        self.write = self.fixture.write
        self.calibration = 'notes/membership/calibration.json'
        self.evaluation = 'notes/membership/evaluation.json'
        self.write(self.calibration, self.manifest('calibration', ['p:one', 'p:two']))
        self.write(self.evaluation, self.manifest('evaluation', ['p:three', 'P:one']))
        self.revision = self.fixture.commit()

    @staticmethod
    def manifest(role, groups):
        return dict(format=group_membership.FORMAT, role=role, namespace='same-registry',
                    unit='person', coverage='declared-complete', groups=groups)

    def cli(self, *, revision=None, calibration=None, evaluation=None, extra=(), membership=True, env=None):
        args = [] if not membership else ['--group-membership', revision or self.revision,
                                           calibration or self.calibration, evaluation or self.evaluation]
        process = subprocess.run([sys.executable, '-B', '-m', 'tuldok_project.decision_rule',
                                  str(self.project), str(self.rule), *extra, *args],
                                 cwd=APP, check=False, capture_output=True, env=env)
        self.assertEqual(process.stderr, b'')
        stdout = process.stdout.decode('utf-8')
        return process.returncode, json.loads(stdout), stdout

    def refusal(self, reason, **arguments):
        status, body, _ = self.cli(**arguments)
        self.assertEqual(status, 1)
        self.assertEqual(body, {'error': {'code': 'group-membership-refused', 'reason': reason}})

    def test_pinned_disjoint_overlap_and_unchanged_legacy(self):
        original = self.cli(membership=False)
        self.assertEqual(original[0], 0)
        self.assertNotIn('group_membership', original[1])
        self.write(self.evaluation, self.manifest('evaluation', ['p:one', 'p:four']))
        before = self.git('status', '--porcelain')
        status, body, raw = self.cli()
        self.assertEqual(status, 0)
        self.assertEqual(body['state'], 'declared')
        self.assertFalse(body['scientific_verification'])
        self.assertNotIn('p:one', raw)
        self.assertNotIn('p:three', raw)
        result = body['group_membership']
        self.assertEqual(result['state'], 'disjoint-in-supplied-manifests')
        self.assertEqual(result['overlap_groups'], 0)
        self.assertEqual(result['revision'], self.revision)
        self.assertEqual(result['project_path'], 'nested/study')
        for key, path in [('calibration', self.calibration), ('evaluation', self.evaluation)]:
            self.assertEqual(result[key], dict(path=path, groups=2,
                                               blob=self.git('rev-parse', f'{self.revision}:nested/study/{path}')))
        self.assertEqual(self.git('status', '--porcelain'), before)
        newer = self.fixture.commit()
        status, body, raw = self.cli(revision=newer)
        self.assertEqual(status, 1)
        self.assertEqual(body['state'], 'conflicting')
        self.assertFalse(body['scientific_verification'])
        self.assertIn({'field': '/sampling', 'kind': 'group-overlap'}, body['issues'])
        self.assertEqual(body['group_membership']['state'], 'overlap')
        self.assertEqual(body['group_membership']['overlap_groups'], 1)
        self.assertNotIn('p:one', raw)
        self.assertEqual(self.cli(membership=False), original)

    def test_unsafe_missing_and_non_commit_selectors(self):
        (self.root / 'outside.json').write_text('{}')
        (self.project / 'notes/membership/link.json').symlink_to('evaluation.json')
        newer = self.fixture.commit()
        for path in ('../outside.json', '/outside.json', 'membership//evaluation.json', 'tuldok.json',
                     'membership/\nnew.json'):
            with self.subTest(path=path):
                self.refusal('invalid-path', evaluation=path)
        self.refusal('distinct-paths-required', calibration=self.evaluation)
        self.refusal('missing-regular-file', revision=newer, evaluation='outside.json')
        self.refusal('missing-regular-file', revision=newer, evaluation='notes/membership/link.json')
        self.refusal('invalid', revision='HEAD')
        self.refusal('unknown-commit', revision='0' * 40)
        self.git('tag', '-am', 'membership tag', 'membership-tag', self.revision)
        self.refusal('commit-required', revision=self.git('rev-parse', 'membership-tag'))

    def test_project_prefix_requires_printable_utf8(self):
        original = self.cli(membership=False)
        invalid = ['study-\u202e']
        if sys.platform != 'win32':
            invalid.append('study\n')
        if sys.platform.startswith('linux'):
            invalid.append('study-\udcff')  # Raw 0xff in the directory name, not valid UTF-8.
        for name in invalid:
            with self.subTest(name=repr(name)):
                self.project = self.project.rename(self.project.with_name(name))
                self.refusal('invalid-project-path', revision=self.fixture.commit())
                self.assertEqual(self.cli(membership=False), original)

        self.project = self.project.rename(self.project.with_name('étude'))
        revision = self.fixture.commit()
        status, result, _ = self.cli(revision=revision)
        self.assertEqual(status, 0)
        membership = result['group_membership']
        self.assertEqual(membership['project_path'], 'nested/étude')
        self.assertEqual(membership['evaluation']['blob'],
                         self.git('rev-parse', f'{revision}:nested/étude/{self.evaluation}'))
        ascii_env = {**os.environ, 'PYTHONIOENCODING': 'ascii:strict'}
        ascii_status, ascii_result, raw = self.cli(revision=revision, env=ascii_env)
        self.assertEqual(ascii_status, 0)
        self.assertEqual(ascii_result, result)
        self.assertTrue(raw.isascii())
        self.assertEqual(self.cli(membership=False, env=ascii_env), original)

    def test_malformed_and_incomplete_metadata(self):
        def changed(**items):
            return self.manifest('evaluation', ['p:three']) | items

        for value, reason in (
            (changed(coverage='unknown'), 'coverage-not-declared-complete'),
            (changed(coverage='partial'), 'coverage-not-declared-complete'),
            (changed(namespace='other-registry'), 'namespace-mismatch'),
            (changed(unit='image'), 'unit-mismatch'),
            (changed(role='calibration'), 'invalid-manifest'),
            (changed(evaluator='never-run.py'), 'invalid-manifest'),
            (changed(groups=[]), 'invalid-group-list'),
            (changed(groups=['p:three', 'p:three']), 'invalid-group-list'),
            (changed(groups=['p:three ']), 'invalid-group-list'),
            (changed(groups=[True]), 'invalid-group-list'),
            (changed(groups=[f'g{n}' for n in range(group_membership.GROUP_LIMIT + 1)]), 'invalid-group-list'),
            ('{"role":1,"role":2}', 'invalid-manifest'),
            (' ' * (group_membership.LIMIT + 1), 'too-large'),
        ):
            with self.subTest(reason=reason):
                self.write(self.evaluation, value)
                self.refusal(reason, revision=self.fixture.commit())

        self.declaration['sampling'] = {'state': 'unknown', 'reason': 'no recorded grouping'}
        self.rule.write_text(json.dumps(self.declaration))
        self.refusal('declared-unit-required')

    def test_public_entry_uses_only_readonly_git_without_driver_or_socket(self):
        guarded = """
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

def unavailable(*args, **kwargs):
    raise AssertionError('do not open a network connection')
socket.socket.connect = unavailable
socket.create_connection = unavailable

popen = subprocess.Popen

def local_git(command, *args, **kwargs):
    assert isinstance(command, list) and command[:2] == ['git', '-C']
    assert command[3] in {'rev-parse', 'cat-file', 'ls-tree'}, command
    assert kwargs['env']['GIT_NO_LAZY_FETCH'] == '1'
    assert not kwargs.get('shell')
    return popen(command, *args, **kwargs)
subprocess.Popen = local_git

runpy.run_module('tuldok_project.decision_rule', run_name='__main__')
"""
        process = subprocess.run([sys.executable, '-B', '-c', guarded, str(self.project), str(self.rule),
                                  '--group-membership', self.revision, self.calibration, self.evaluation],
                                 capture_output=True, text=True, check=False, cwd=APP)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads(process.stdout)['group_membership']['overlap_groups'], 0)

    def test_optional_verified_comparison_must_have_same_project_revision(self):
        self.declaration['endpoint'].update(metric='cost', units='ms/output')
        self.rule.write_text(json.dumps(self.declaration))
        report = self.root / 'comparison.json'
        report.write_text(json.dumps(self.fixture.compare(self.revision)))
        status, result, _ = self.cli(extra=['--comparison', str(report)])
        self.assertEqual(status, 0)
        self.assertEqual(result['group_membership']['revision'], result['comparison_evidence']['revision'])
        self.write('later.md', 'new revision')
        later = self.fixture.commit()
        self.refusal('comparison-revision-or-project-mismatch', revision=later, extra=['--comparison', str(report)])
