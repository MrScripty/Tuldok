"""Round trip the optional script output through the existing live readers."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import case_inspection, reporting_v1, training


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
        trace, reason = case_inspection._trace(str(self.root), 'item', 'error', 1)
        self.assertIsNone(reason)
        self.assertEqual(trace[0]['prediction'], 3)
        with self.assertRaises(FileExistsError):
            log.predictions([])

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
