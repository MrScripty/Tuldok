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
                self.assertEqual(refused.getvalue(), '')
                self.assertIn('Choose a new file', error.getvalue())
                self.assertEqual(json.loads(output.read_text(encoding='utf-8')), report)
