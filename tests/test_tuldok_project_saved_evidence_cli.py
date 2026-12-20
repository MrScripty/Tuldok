"""Portable CLI owns presentation and exclusive publication, not scientific calculations."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tuldok_project.__main__ import main
import test_tuldok_project_saved_comparison as git_fixture


class SavedEvidenceCLITests(unittest.TestCase):
    def test_same_report_on_stdout_and_disk_and_no_overwrite(self):
        argv = ['compare-saved-evidence', '/project', '--revision', 'a' * 40,
                '--baseline-benchmark', 'one', '--baseline-subject', 'base',
                '--candidate-benchmark', 'two', '--candidate-subject', 'next',
                '--metric', 'loss', '--json']
        report = {'revision': 'a' * 40, 'label': 'K1 · café', 'pairing': {'state': 'unavailable'}}
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary, 'comparison.json')
            stdout = io.StringIO()
            with patch('tuldok_project.saved_comparison.compare', return_value=report) as compare:
                with redirect_stdout(stdout), redirect_stderr(io.StringIO()):
                    self.assertEqual(main([*argv, '--save-review', str(output)]), 0)
                compare.assert_called_once_with('/project', revision='a' * 40, metric='loss',
                                                baseline_benchmark='one', baseline_subject='base',
                                                candidate_benchmark='two', candidate_subject='next')
                self.assertEqual(json.loads(stdout.getvalue()), report)
                self.assertEqual(json.loads(output.read_text(encoding='utf-8')), report)
                self.assertEqual({p.name for p in Path(temporary).iterdir()}, {output.name})
                with redirect_stdout(io.StringIO()) as refused, redirect_stderr(io.StringIO()) as error:
                    self.assertEqual(main([*argv, '--save-review', str(output)]), 1)
                self.assertEqual(json.loads(refused.getvalue()),
                                 {'error': {'code': 'output-exists', 'next_action': 'choose-new-output-file'}})
                self.assertIn('Choose a new file', error.getvalue())
                self.assertEqual(json.loads(output.read_text(encoding='utf-8')), report)

    def test_runtime_refusal_has_no_error_text_or_paths_in_json(self):
        from tuldok_project.snapshot import SnapshotError

        args = ['compare-saved-evidence', '/local/private/project', '--revision', '4' * 40,
                '--baseline-benchmark', 'one', '--baseline-subject', 'base',
                '--candidate-benchmark', 'two', '--candidate-subject', 'next',
                '--metric', 'loss']
        error = SnapshotError('private path in diagnostic', 'unknown-commit', files=['/local/private'])
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary, 'report.json')
            with patch('tuldok_project.saved_comparison.compare', side_effect=error):
                for flags in ([], ['--json']):
                    with self.subTest(flags=flags):
                        stderr, stdout = io.StringIO(), io.StringIO()
                        with redirect_stdout(stdout), redirect_stderr(stderr):
                            self.assertEqual(main([*args, *flags, '--save-review', str(output)]), 1)
                        self.assertEqual(stderr.getvalue(), 'private path in diagnostic\n')
                        if flags:
                            self.assertEqual(json.loads(stdout.getvalue()), {'error': {
                                'code': 'unknown-commit', 'next_action': 'use-checkout-containing-revision'}})
                        else:
                            self.assertEqual(stdout.getvalue(), '')
                        self.assertFalse(output.exists())

    def test_check_review_dispatch_and_reject_mixed_modes(self):
        argv = ['compare-saved-evidence', '/project', '--check-review', 'saved.json']
        with patch('tuldok_project.saved_comparison.check_review', return_value={'metric': 'loss'}) as check:
            with redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(argv), 0)
            self.assertEqual(json.loads(stdout.getvalue()), {'metric': 'loss'})
            check.assert_called_once_with('/project', 'saved.json')
            for extra in (['--metric', 'loss'], ['--save-review', 'other.json']):
                with redirect_stderr(io.StringIO()) as diagnostic:
                    self.assertEqual(main([*argv, *extra]), 2)
                self.assertIn('without manual selectors', diagnostic.getvalue())
            self.assertEqual(check.call_count, 1)

    def test_check_review_refusal_remains_machine_readable(self):
        from tuldok_project.snapshot import SnapshotError

        argv = ['compare-saved-evidence', '/project', '--check-review', 'saved.json', '--json']
        with patch('tuldok_project.saved_comparison.check_review', side_effect=SnapshotError('edited', 'stale')):
            with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()):
                self.assertEqual(main(argv), 1)
            self.assertEqual(json.loads(stdout.getvalue()), {
                'error': {'code': 'stale', 'next_action': 'review-saved-report-and-producer'}})

    def test_pinned_review_rechecks_exact_note_without_the_working_file(self):
        fixture = git_fixture.SavedComparisonTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        original = fixture.compare()
        note = fixture.project / 'notes' / 'reports' / 'prior.json'
        bytes_ = (json.dumps(original, indent=2) + '\r\n').encode()
        fixture.write('notes/reports/prior.json', bytes_.decode())
        revision = fixture.commit()
        self.assertNotEqual(revision, original['revision'])
        fixture.git('checkout', '--detach', original['revision'])
        self.assertFalse(note.exists())
        argv = ['compare-saved-evidence', str(fixture.project)]
        pinned = [*argv, '--from-review-note', 'reports/prior.json', revision, '--compact']
        with patch('tuldok_project.saved_comparison.check_review_bytes',
                   wraps=git_fixture.saved_comparison.check_review_bytes) as check:
            output = self.invoke(pinned)
            self.assertEqual(output[0], 0)
            self.assertEqual(json.loads(output[1]), original)
            self.assertEqual(output[2], '')
            check.assert_called_once()
            self.assertEqual(check.call_args.args, (str(fixture.project), bytes_))
        self.assertFalse(note.exists())
        self.assertEqual(fixture.git('status', '--porcelain'), '')
        fixture.write('notes/reports/prior.json', 'Invalid mutable report, do not use.')
        working = self.invoke([*argv, '--check-review', str(note), '--compact'])
        self.assertEqual(json.loads(working[1])['error']['code'], 'invalid')
        self.assertEqual(self.invoke(pinned), output)
        note.write_bytes(bytes_)
        self.assertEqual(self.invoke([*argv, '--check-review', str(note), '--compact']), output)

    def test_pinned_review_refuses_untrusted_paths_nonexact_revisions_and_reassigned_projects(self):
        fixture = git_fixture.SavedComparisonTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        report = fixture.compare()
        fixture.write('notes/prior.json', report)
        valid = fixture.commit()
        (fixture.project / 'notes' / 'alias.json').symlink_to('prior.json')
        fixture.write('notes/stale.json', {**report, 'metric': 'wrong'})
        bad_note = fixture.commit()
        fixture.write('tuldok.json', {'format': 'tuldok_project_v1', 'id': 'b' * 32, 'name': 'Another project'})
        reassigned = fixture.commit()
        argv = ['compare-saved-evidence', str(fixture.project), '--from-review-note']
        fixture.git('tag', '-a', 'annotated', '-m', 'Trial revision', valid)
        for file, commit, code in [('PRIVATE/../../prior.json', valid, 'invalid'),
                                   ('/PRIVATE/prior.json', valid, 'invalid'),
                                   ('PRIVATE.json', valid, 'not-found'),
                                   ('alias.json', bad_note, 'not-found'),
                                   ('prior.json', 'HEAD', 'invalid'),
                                   ('prior.json', valid[:12], 'invalid'),
                                   ('prior.json', valid + '\n', 'invalid'),
                                   ('prior.json', fixture.git('rev-parse', 'annotated'), 'invalid'),
                                   ('prior.json', 'f' * len(valid), 'unknown-commit'),
                                   ('prior.json', reassigned, 'stale')]:
            with self.subTest(file=file, commit=commit):
                returned, stdout, stderr = self.invoke([*argv, file, commit, '--json'])
                self.assertEqual(returned, 1)
                self.assertEqual(json.loads(stdout)['error']['code'], code)
                self.assertNotIn('PRIVATE', stdout + stderr)
                self.assertNotIn(str(fixture.repository), stdout + stderr)
        for flags in (['--revision', valid], ['--check-review', 'elsewhere.json'], ['--metrics', 'loss'],
                      ['--metric', 'loss'], ['--save-review', 'new.json'], ['--coverage']):
            with self.subTest(flags=flags), patch('tuldok_project.saved_comparison.check_review_note',
                                                 side_effect=AssertionError('read before usage check')):
                self.assertEqual(self.invoke([*argv, 'prior.json', valid, *flags])[0], 2)

    def test_pinned_review_rejects_a_sha256_abbreviation_and_accepts_full_sha256_revision(self):
        fixture = git_fixture.SavedComparisonTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        # Changing object format requires a fresh repository. Reuse only the fixture definitions/results.
        from shutil import copytree
        normal = fixture.repository
        sha256 = normal / 'sha256'
        sha256.mkdir()
        copytree(fixture.project, sha256 / 'nested' / 'study')
        initialized = subprocess.run(['git', '-C', str(sha256), 'init', '-q', '--object-format=sha256'],
                                     capture_output=True)
        if initialized.returncode:
            self.skipTest('Installed Git does not support SHA-256 repositories')
        fixture.repository, fixture.project = sha256, sha256 / 'nested' / 'study'
        fixture.revision = fixture.commit()
        original = fixture.compare()
        fixture.write('notes/original.json', original)
        note_revision = fixture.commit()
        fixture.git('checkout', '--detach', fixture.revision)
        self.assertEqual(len(note_revision), 64)
        argv = ['compare-saved-evidence', str(fixture.project), '--from-review-note', 'original.json']
        result = self.invoke([*argv, note_revision, '--compact'])
        self.assertEqual((result[0], result[2]), (0, ''))
        self.assertEqual(json.loads(result[1]), original)
        invalid = self.invoke([*argv, note_revision[:40], '--compact'])
        self.assertEqual(invalid[0], 1)
        self.assertEqual(json.loads(invalid[1])['error']['code'], 'invalid')
        abbreviated_report = {**original, 'revision': fixture.revision[:40]}
        fixture.write('notes/abbrev.json', abbreviated_report)
        abbrev_revision = fixture.commit()
        invalid = self.invoke(['compare-saved-evidence', str(fixture.project), '--from-review-note',
                               'abbrev.json', abbrev_revision, '--compact'])
        self.assertEqual(invalid[0], 1)
        self.assertEqual(json.loads(invalid[1])['error']['code'], 'invalid')

    @staticmethod
    def invoke(args):
        with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()) as stderr:
            try:
                status = main(args)
            except SystemExit as error:
                status = error.code
        return status, stdout.getvalue(), stderr.getvalue()
