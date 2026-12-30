"""Local information, calibration separation and direction of paired effects."""
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Run with CPU NumPy.')
class DensitySignals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        example = Path(__file__).resolve().parents[1]/'examples/plume-jepa'
        with patch.object(sys, 'path', [str(example), *sys.path]), patch.dict(sys.modules):
            cls.scores = runpy.run_path(str(example/'signal_scores.py'))

    def test_joint_recovers_extra_information_without_reading_neighbors(self):
        random = np.random.default_rng(4)
        d, m, x, y = random.normal(size=(4, 3, 24, 24))
        target = 2+d**3-3*m
        forecasts = self.scores['predict']((d, m, target), (x, y), 3)
        np.testing.assert_allclose(forecasts[3], 2+x**3-3*y, atol=1e-12)
        self.assertFalse(np.allclose(forecasts[2], forecasts[3]))
        x[:, 1, 0] += 4
        changed = self.scores['predict']((d, m, target), (x, y), 3)
        np.testing.assert_array_equal(forecasts[:4, :, 0, 0], changed[:4, :, 0, 0])
        self.assertFalse(np.allclose(forecasts[4, :, 0, 0], changed[4, :, 0, 0]))

    def test_other_test_futures_cannot_change_the_first_score(self):
        random = np.random.default_rng(74)
        fields = {name: random.normal(size=(96, 2, 24, 24)) for name in
                  ('sharp', 'sharp/test/1/direct/density', 'sharp/test/1/direct/magnitude')}
        args = fields, 'test', 1, 'direct', 'sharp', 'sharp', 3
        initial = self.scores['assess'](*args)
        fields['sharp'][33:] *= 100
        later = self.scores['assess'](*args)
        np.testing.assert_array_equal(initial[:, 0], later[:, 0])
        self.assertFalse(np.allclose(initial[:, 1:], later[:, 1:]))

    def test_singular_design_fails(self):
        x = np.ones((4, 24, 24))
        with self.assertRaisesRegex(ValueError, 'rank'):
            self.scores['predict']((x, x, x), (x, x), 3)

    def test_extra_improvement_must_exceed_half_the_original_gap(self):
        scores = np.array([[8., 6., 5., 5., 3.], [4., 4., 6., 4., 4.]])
        report = self.scores['report']
        self.assertEqual(report(scores)['excess'], 2)
        self.assertEqual(report(scores)['passes'], 0)
        scores[1, 3] = 3.9
        self.assertEqual(report(scores)['passes'], 1)
        self.assertEqual(report(scores[::-1])['passes'], 0)
