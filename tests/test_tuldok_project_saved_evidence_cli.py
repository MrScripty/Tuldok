"""Portable CLI owns presentation and exclusive publication, not scientific calculations."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tuldok_project.__main__ import main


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

    def test_explicit_metrics_dispatch_and_batch_modes(self):
        args = ['compare-saved-evidence', '/project', '--revision', 'a' * 40,
                '--baseline-benchmark', 'one', '--baseline-subject', 'base',
                '--candidate-benchmark', 'two', '--candidate-subject', 'next',
                '--metrics', 'loss', 'cost', '--json']
        reports = [{'format': 'tuldok_saved_comparison_v1', 'metric': m} for m in ('loss', 'cost')]
        with patch('tuldok_project.saved_comparison.compare_many', return_value=reports) as compare:
            with redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(args), 0)
            self.assertEqual(json.loads(stdout.getvalue()), reports)
            self.assertEqual(compare.call_args.kwargs['metrics'], ['loss', 'cost'])
            with tempfile.TemporaryDirectory() as temporary:
                destination = Path(temporary, 'not-a-batch-receipt.json')
                with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()):
                    self.assertEqual(main([*args, '--save-review', str(destination)]), 2)
                self.assertFalse(destination.exists())
                self.assertEqual(stdout.getvalue(), '')
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as mixed:
            main([*args, '--metric', 'loss'])
        self.assertEqual(mixed.exception.code, 2)

    def test_failed_batch_emits_only_refusal_not_partial_reports(self):
        from tuldok_project.snapshot import SnapshotError

        args = ['compare-saved-evidence', '/project', '--revision', 'a' * 40,
                '--baseline-benchmark', 'one', '--baseline-subject', 'base',
                '--candidate-benchmark', 'two', '--candidate-subject', 'next',
                '--metrics', 'cost', 'missing', '--json']
        with patch('tuldok_project.saved_comparison.compare_many',
                   side_effect=SnapshotError('no such metric', 'not-found')):
            with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()):
                self.assertEqual(main(args), 1)
            self.assertEqual(json.loads(stdout.getvalue()), {'error': {
                'code': 'not-found', 'next_action': 'check-selection-and-committed-evidence'}})

    def test_compact_preserves_single_batch_saved_and_refusal_values(self):
        from tuldok_project.snapshot import SnapshotError
        args = ['compare-saved-evidence', '/project', '--revision', 'a' * 40,
                '--baseline-benchmark', 'one', '--baseline-subject', 'base',
                '--candidate-benchmark', 'two', '--candidate-subject', 'next']
        report = {'format': 'tuldok_saved_comparison_v1', 'label': 'café · α', 'count': 2}
        for flag, target, value in [(['--metric', 'loss'], 'compare', report),
                                    (['--metrics', 'loss', 'time'], 'compare_many', [report, report])]:
            outputs = []
            with patch('tuldok_project.saved_comparison.' + target, return_value=value):
                for style in ([], ['--compact']):
                    with redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(main([*args, *flag, *style]), 0)
                    outputs.append(out.getvalue())
            self.assertEqual(json.loads(outputs[0]), json.loads(outputs[1]))
            self.assertEqual(len(outputs[1].splitlines()), 1)
            self.assertIn('café · α', outputs[1])
            self.assertLess(len(outputs[1].encode()), len(outputs[0].encode()))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'review.json')
            with patch('tuldok_project.saved_comparison.compare', return_value=report):
                with redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main([*args, '--metric', 'loss', '--compact',
                                           '--save-review', str(path)]), 0)
                self.assertEqual(json.loads(path.read_text()), json.loads(out.getvalue()))
        with patch('tuldok_project.saved_comparison.compare',
                   side_effect=SnapshotError('private', 'invalid')):
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                self.assertEqual(main([*args, '--metric', 'loss', '--compact']), 1)
            self.assertEqual(len(out.getvalue().splitlines()), 1)
            self.assertEqual(json.loads(out.getvalue())['error']['code'], 'invalid')
