"""Check steering exchanges with known fields and fit effects."""
import importlib.util
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Run with CPU NumPy.')
class Steering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1]/'examples/plume-jepa/steering_scores.py'
        spec = importlib.util.spec_from_file_location('steering_scores', path)
        cls.scores = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.scores)

    def test_cross_before_computing_gradient_magnitude(self):
        truth = np.zeros((1, 3, 24, 24))
        truth[..., 0, 0] = 1
        pair = truth * np.array([[1, 3, 2], [3, 1, 1]])[:, None, :, None, None]
        errors, control = self.scores.exchange(pair, truth, 'via_density', 'neutral')
        # JD's first density is zero. Taking magnitudes before adding would lose the sign.
        np.testing.assert_array_equal(errors[:, 0], [[0, 2], [3, 1], [1, 1], [2, 0]])
        np.testing.assert_array_equal(control[:, 0], [1, 0])
        midpoint, _ = self.scores.exchange(pair, truth, 'density', 'midpoint')
        np.testing.assert_array_equal(midpoint[:, 0], [[0, 2], [2, 0], [0, 2], [2, 0]])

    def test_replacement_order_and_omissions(self):
        first = self.scores.effects([4, 1, 3, 0], [2, 1], 'learned')
        other = self.scores.effects([0, 3, 2, 4], [1, 2], 'density')
        self.assertEqual(other['response_first'], 2)
        self.assertEqual(other['response_last'], 3)
        summary = self.scores.summarize([first, other])
        self.assertEqual(summary['response_passes'], 1)
        self.assertEqual(summary['response_omissions_passing'], 1)
        with self.assertRaises(ValueError):
            self.scores.summarize([first])

    def test_require_neutral_control_and_defined_errors(self):
        truth = np.ones((2, 3, 24, 24))
        pair = np.stack([truth, truth])
        with self.assertRaises(ValueError):
            self.scores.exchange(pair[:, :, :2], truth, 'density', 'neutral')
        with self.assertRaises(ValueError):
            self.scores.exchange(pair, truth, 'via_density', 'neutral')
        pair[0, 0, 2] = np.nan
        with self.assertRaises(ValueError):
            self.scores.exchange(pair, truth, 'density', 'midpoint')
