"""Check the component exchange and guard against fitting on test futures."""
import importlib.util
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Run with CPU NumPy.')
class Patterns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1]/'examples/plume-jepa/pattern_scores.py'
        spec = importlib.util.spec_from_file_location('pattern_scores', path)
        cls.scores = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.scores)

    def setUp(self):
        y, x = np.indices((24, 24))*np.pi/12
        self.a, self.b, self.other = np.cos(6*x), np.sin(2*y), 5+np.sin(7*x)

    def test_swaps_preserve_recipient_offset_and_fine_detail(self):
        field = 2*self.a + self.other
        donor = 3*self.b - self.other
        shape, strength = self.scores.exchange(field, donor)
        np.testing.assert_allclose(shape, 2*self.b + self.other, atol=1e-12)
        np.testing.assert_allclose(strength, 3*self.a + self.other, atol=1e-12)
        with self.assertRaises(ValueError):
            self.scores.exchange(field, np.zeros_like(donor))
        with self.assertRaises(ValueError):
            self.scores.exchange(donor, field*np.nan)

    def test_scales_ignore_test_targets_and_clip_negative_fits(self):
        field = np.broadcast_to(self.a, (96, 2, 24, 24))
        truth = 2*field
        truth[32:] *= 5
        self.assertAlmostEqual(self.scores.calibrate(field, truth), 2.)
        self.assertEqual(self.scores.calibrate(field, -truth), 0.)

    def test_improvement_sign_is_relative_to_the_expected_winner(self):
        # Rows are raw, shape, strength and calibrated, with direct then JEPA.
        errors = np.array([[5., 3.], [2., 4.], [6., 1.], [4., 2.]])
        self.assertEqual(self.scores.gains(errors, 'learned'), (2., 3., 1., -1., -2., 2.))
        self.assertEqual(self.scores.gains(errors, 'via_density'), (-2., -1., -3., 2., 1., -2.))
