"""Fixed-panel sensitivity retains whole paired fits and the same seeds across routes."""
import importlib.util
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Requires NumPy')
class SixSubsets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parents[1]/'examples/plume-jepa/six_subsets.py'
        spec = importlib.util.spec_from_file_location('six_subsets', path)
        cls.analysis = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.analysis)

    def test_one_tied_half_and_one_influential_seed(self):
        six = {i: np.zeros((2, 2, 64)) for i in range(6)}
        twelve = {i: np.zeros((2, 2, 64)) for i in reversed(range(10, 22))}
        for i, pair in twelve.items():
            pair[:, 1] = 1
            if i < 16:
                pair[0, 0] = -1
            if i == 10:
                pair[1, 0] = -3
        report, rows, counts = self.analysis.analyze(six, twelve)
        self.assertEqual(report['sharp']['reversals'], 923)
        self.assertEqual(report['ordinary']['reversals'], 462)
        self.assertEqual(report['ordinary']['always'], 0)
        self.assertEqual(len(rows), 1848)
        self.assertEqual(rows[0]['seeds'], '10 11 12 13 14 15')
        self.assertEqual(rows[1]['seeds'], rows[0]['seeds'])
        self.assertEqual(rows[1]['change'], 1.5)
        self.assertEqual(rows[-1]['families'], 0)
        np.testing.assert_array_equal(counts[0], 923)
        np.testing.assert_array_equal(counts[1], 462)
        twelve[0] = twelve.pop(10)
        with self.assertRaises(ValueError):
            self.analysis.analyze(six, twelve)

    def test_complete_panel_reordered_and_missing(self):
        values = [dict(case=f'scene-{i}', metric=w, value=i+n, group=dict(method=m, future=f))
                  for w in ('ordinary', 'sharp') for i in reversed(range(64)) for m in ('density', 'magnitude')
                  for n, f in enumerate(('turn', 'continue'))]
        data = dict(benchmark='test', subject='direct', values=values)
        result = self.analysis.errors(data, 'direct', 0)
        self.assertEqual(result[1, 0, 8], 8.5)
        with self.assertRaises(ValueError):
            self.analysis.errors(data, 'jepa', 0)
        missing = values.pop()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.analysis.errors(data, 'direct', 0)
        for bad in (values[0], dict(missing, value=float('nan')), dict(missing, value=-1)):
            with self.assertRaisesRegex(ValueError, 'Duplicate or invalid'):
                self.analysis.errors(dict(data, values=values+[bad]), 'direct', 0)
