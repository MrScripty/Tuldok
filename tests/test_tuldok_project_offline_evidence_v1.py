"""Public local evidence wrappers share the existing guarded CLI readers and refusals."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_tuldok_project_saved_comparison as fixtures
from tuldok_project import case_context, saved_comparison, snapshot, v1

ROOT = Path(__file__).resolve().parents[1]
GUARD = r'''
import importlib.abc, json, socket, subprocess, sys
attempts = []
class NoDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] == 'psycopg':
            attempts.append(fullname)
            raise ModuleNotFoundError('Driver deliberately unavailable', name=fullname)
sys.meta_path.insert(0, NoDriver())
try:
    import psycopg
except ModuleNotFoundError as error:
    assert error.name == 'psycopg'
else:
    raise AssertionError('Driver guard failed')
attempts.clear()
def forbidden(*a, **kw):
    raise AssertionError('No sockets or project processes are permitted')
socket.socket.connect = forbidden
original = subprocess.Popen
commands = []
def git_only(command, *a, **kw):
    assert isinstance(command, (list, tuple)) and command[0] == 'git', command
    assert command[1] == '-C' and command[3] in {'rev-parse', 'cat-file', 'ls-tree'}, command
    assert not kw.get('shell'), kw
    assert kw.get('env', {}).get('GIT_NO_LAZY_FETCH') == '1', kw
    commands.append(command)
    return original(command, *a, **kw)
subprocess.Popen = git_only
from tuldok_project import v1
mode, operation, directory, selection = sys.argv[1:]
selection = json.loads(selection)
if mode == 'api':
    try:
        result = v1.capabilities() if operation == 'capabilities' else getattr(v1, operation)(directory, **selection)
        print(json.dumps(result))
        status = 0
    except v1.Error as error:
        print(json.dumps({'error': {'code': error.code}}))
        status = 1
else:
    from tuldok_project.__main__ import main
    if operation == 'read_case_context':
        arguments = ['case-context', directory]
    else:
        arguments = ['compare-saved-evidence', directory, '--json']
    for key, value in selection.items():
        arguments += ['--check-review' if key == 'path' else '--' + key.replace('_', '-')]
        arguments += value if isinstance(value, list) else [value]
    status = main(arguments)
assert not attempts
assert not any(n == 'psycopg' or n.startswith('psycopg.') for n in sys.modules)
assert not {'tuldok_project.store', 'tuldok_project.builds', 'tuldok_project.service'} & sys.modules.keys()
assert commands or operation == 'capabilities'
sys.exit(status)
'''


class PublicOfflineEvidence(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.SavedComparisonTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.project = self.fixture.project
        self.selection = dict(revision=self.fixture.revision, baseline_benchmark='short',
                              baseline_subject='fit', candidate_benchmark='long',
                              candidate_subject='fit', metric='cost')
        self.review = self.fixture.repository / 'comparison.json'
        self.review.write_text(json.dumps(saved_comparison.compare(self.project, **self.selection)))

    def paired(self, operation, selection, error=None):
        before = {str(p): p.read_bytes() for p in self.project.rglob('*') if p.is_file()}
        env = {k: value for k, value in os.environ.items() if not k.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        reports = []
        for mode in ('api', 'cli'):
            run = subprocess.run([sys.executable, '-B', '-c', GUARD, mode, operation,
                                  str(self.project), json.dumps(selection)],
                                 cwd=self.fixture.repository, env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, int(error is not None), run.stderr)
            report = json.loads(run.stdout)
            if error:
                self.assertEqual(report['error']['code'], error)
            else:
                self.assertEqual(run.stderr, '')
            reports.append(report)
        if not error:
            self.assertEqual(*reports)
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.project.rglob('*') if p.is_file()})
        return reports[0]

    def test_guarded_compare_recheck_context_parity(self):
        report = self.paired('compare_saved_evidence', self.selection)
        self.assertEqual(report['pairing']['state'], 'unavailable')
        self.assertEqual(self.paired('check_saved_evidence', {'path': str(self.review)}), report)
        context = self.paired('read_case_context', dict(revision=self.fixture.revision,
                                                       benchmark='short', subject='fit'))
        self.assertFalse(context['scientific_verification'])
        self.assertEqual(set(context['sampling'].values()), {'unknown'})

    def test_guarded_batch_has_same_single_report_and_typed_refusals(self):
        selection = dict(self.selection)
        del selection['metric']
        report = self.paired('compare_saved_evidence_many', dict(selection, metrics=['cost']))
        self.assertEqual(report, [saved_comparison.compare(self.project, **self.selection)])
        self.paired('compare_saved_evidence_many', dict(selection, metrics=['cost', 'missing']), 'not-found')
        self.paired('compare_saved_evidence_many', dict(selection, metrics=['cost', 'cost']), 'invalid')

    def test_guarded_unknown_revision_and_stale_refusals(self):
        self.paired('compare_saved_evidence', dict(self.selection, revision='0' * 40), 'unknown-commit')
        self.paired('read_case_context', dict(revision='0' * 40, benchmark='short', subject='fit'), 'unknown-commit')
        report = json.loads(self.review.read_text())
        report['candidate']['summary']['count'] = 99
        self.review.write_text(json.dumps(report))
        self.paired('check_saved_evidence', {'path': str(self.review)}, 'stale')
        report['revision'] = '0' * 40
        self.review.write_text(json.dumps(report))
        self.paired('check_saved_evidence', {'path': str(self.review)}, 'unknown-commit')

    def test_expected_errors_are_public_and_unexpected_errors_are_not_hidden(self):
        with self.assertRaises(v1.Error) as failure:
            v1.compare_saved_evidence(self.project, **dict(self.selection, revision='0' * 40))
        self.assertEqual(failure.exception.code, 'unknown-commit')
        self.assertIn('use-checkout-containing-revision', str(failure.exception))
        self.assertNotIn(str(self.project), str(failure.exception))
        with self.assertRaises(v1.Error) as failure:
            v1.check_saved_evidence(self.project, self.review.parent / 'absent.json')
        self.assertEqual(failure.exception.code, 'invalid')
        for directory in (None, 'bad\0directory'):
            with self.assertRaises(v1.Error) as failure:
                v1.compare_saved_evidence(directory, **self.selection)
            self.assertEqual(failure.exception.code, 'invalid')
        for module, function, public, arguments in (
                (saved_comparison, 'compare', v1.compare_saved_evidence, self.selection),
                (saved_comparison, 'check_review', v1.check_saved_evidence, {'path': self.review}),
                (case_context, 'inspect', v1.read_case_context,
                 dict(revision=self.fixture.revision, benchmark='short', subject='fit'))):
            with patch.object(module, function, side_effect=snapshot.SnapshotError(
                    '/private/owner/input secret selector stderr', 'unknown-commit')):
                with self.assertRaises(v1.Error) as failure:
                    public(self.project, **arguments)
                self.assertEqual(failure.exception.code, 'unknown-commit')
                self.assertNotIn('private', str(failure.exception))
                self.assertNotIn('secret', str(failure.exception))
                self.assertIn('use-checkout-containing-revision', str(failure.exception))
            with patch.object(module, function, side_effect=OSError('private detail')):
                with self.assertRaises(v1.Error) as failure:
                    public(self.project, **arguments)
                self.assertEqual(failure.exception.code, 'io-failed')
                self.assertNotIn('private detail', str(failure.exception))
            with patch.object(module, function, side_effect=RuntimeError('implementation bug')):
                with self.assertRaisesRegex(RuntimeError, 'implementation bug'):
                    public(self.project, **arguments)

    def test_capabilities_discover_public_readers_without_changing_managed_operations(self):
        from tuldok_project import operations, saved_comparison_refusal
        capabilities = v1.capabilities()
        self.assertEqual(capabilities['version'], 1)
        self.assertEqual(set(capabilities['operations']), {op.name for op in operations.OPERATIONS})
        offline = capabilities['offline_evidence']
        self.assertFalse(offline['requires_database'])
        self.assertFalse(offline['mutation'])
        self.assertFalse(offline['scientific_verification'])
        self.assertEqual(offline['next_actions'], saved_comparison_refusal.actions())
        import inspect
        for name in ('compare_saved_evidence', 'check_saved_evidence', 'read_case_context'):
            spec = offline[name]
            self.assertEqual(spec['python'], 'v1.' + name)
            self.assertEqual(set(spec['arguments']['required']), set(inspect.signature(getattr(v1, name)).parameters))
        offline['next_actions'].clear()
        self.assertIn('unknown-commit', v1.capabilities()['offline_evidence']['next_actions'])
        offline['compare_saved_evidence']['result_keys'].clear()
        self.assertIn('format', offline['check_saved_evidence']['result_keys'])
        run = subprocess.run([sys.executable, '-B', '-c', GUARD, 'api', 'capabilities',
                              str(self.project), '{}'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('offline_evidence', json.loads(run.stdout))
