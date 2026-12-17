"""Round trip the optional script output through the existing live readers."""
import os
from pathlib import Path
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import case_inspection, measurements_v1, reporting_v1, result_rows, training


class Reporting(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.run = training.Run('ordinary', 'running', str(self.root))
        self.addCleanup(training.forget)

    def test_dependency_free_worker_and_live_views(self):
        subprocess.run([sys.executable, '-S', '-c',
                        'from tuldok_project.reporting_v1 import Reporter'], cwd=Path(__file__).resolve().parents[1],
                       check=True)
        log = reporting_v1.Reporter(self.root)
        log.metrics(1, loss=2.5)
        self.assertEqual(training.overview(self.run)['last_step'], 1)
        log.metrics(2, loss=0.125)
        (self.root / 'weights.bin').write_bytes(b'local')
        log.checkpoint(2, 'weights.bin', loss=0.125)
        view = training.overview(self.run)
        self.assertEqual(view['lines'], 2)
        self.assertEqual(view['checkpoints'][0]['figures']['loss'], 0.125)
        log.predictions([dict(case='item', target=2, prediction=3, error=1)])
        trace, reason = case_inspection._trace((self.root / 'predictions.json').read_bytes(), 'item', 'error', 1)
        self.assertIsNone(reason)
        self.assertEqual(trace[0]['prediction'], 3)
        with self.assertRaises(FileExistsError):
            log.predictions([])

    def test_evaluator_runs_without_dependencies_and_preserves_the_first_file(self):
        module = self.root / 'measurements_v1.py'
        module.write_bytes(Path(measurements_v1.__file__).read_bytes())
        path = self.root / 'values.json'
        source = """from measurements_v1 import write_results
write_results('values.json', benchmark='score', subject='candidate',
              values=(dict(case=str(i), metric='loss', value=i / 2) for i in range(2)))
"""
        doc = dict(subjects=[dict(name='candidate')], metrics=[dict(id='loss')])
        for revision in ('', 'f' * 40):
            env = dict(os.environ, TULDOK_SNAPSHOT_COMMIT=revision)
            if not revision:
                del env['TULDOK_SNAPSHOT_COMMIT']
            subprocess.run([sys.executable, '-B', '-E', '-S', '-c', source], env=env, cwd=self.root, check=True)
            raw = path.read_bytes()
            parsed, problems = result_rows.check_values(raw, {'score': doc}.get)
            self.assertEqual(problems, [])
            self.assertEqual(parsed.commit, revision)
            self.assertEqual([r.value for r in parsed.values], [0, 0.5])
            with self.assertRaises(FileExistsError):
                measurements_v1.write_results(path, benchmark='score', subject='candidate',
                                              values=[dict(case='1', metric='loss', value=3)])
            self.assertEqual(path.read_bytes(), raw)
            path.unlink()

    def test_refuse_empty_nonfinite_and_oversize_values_before_opening_a_file(self):
        path = self.root / 'values.json'
        for values in [[], [dict(case='1', metric='loss', value=float('nan'))]]:
            with self.assertRaises(ValueError):
                measurements_v1.write_results(path, benchmark='score', subject='candidate', values=values)
        with patch.object(measurements_v1, 'VALUES_LIMIT', 20), self.assertRaises(ValueError):
            measurements_v1.write_results(path, benchmark='score', subject='candidate',
                                          values=[dict(case='1', metric='loss', value=3)])
        self.assertFalse(path.exists())

    def test_invalid_entries_do_not_poison_later_readings(self):
        log = reporting_v1.Reporter(self.root)
        with self.assertRaises(ValueError):
            log.metrics(1, loss=float('nan'))
        with self.assertRaises(ValueError):
            log.metrics(-1, score=1)
        with self.assertRaises(ValueError):
            log.checkpoint(1, '../private')
        with self.assertRaises(ValueError):
            log.predictions([dict(case='a', target=0, prediction=float('nan'))])
        self.assertFalse((self.root / 'predictions.json').exists())
        log.metrics(2, loss=1)
        self.assertEqual(training.overview(self.run)['lines'], 1)
