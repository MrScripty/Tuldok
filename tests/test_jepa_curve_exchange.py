"""Check W59 component swaps against a known partial regression and a joint fit."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Run with NumPy.')
class Calibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1]/'examples/plume-jepa'
        with patch.object(sys, 'path', [str(path), *sys.path]):
            import curve_exchange
        cls.study = curve_exchange

    def setUp(self):
        self.rng = np.random.default_rng(417)
        self.density = self.rng.normal(size=120)
        self.signal = self.rng.normal(size=120)

    def test_known_residual_and_weight(self):
        # Repeated density levels make the extra signal orthogonal to the entire curve.
        x = np.repeat(np.arange(6.), 2)
        noise = np.tile([-1., 1.], 6)
        a, b, weight = self.study.fit(x, x**3+noise, 4-3*x+2*noise, 3)
        np.testing.assert_allclose(a, [4, -3, 0, 0], atol=1e-10)
        np.testing.assert_allclose(b, [0, 0, 0, 1], atol=1e-10)
        self.assertAlmostEqual(weight, 2)

    def test_joint_forecasts_on_new_points_and_all_exchange_orders(self):
        x, z = self.density, self.signal
        u, v = self.rng.normal(size=(2, 18))
        for degree in (1, 3):
            y = self.rng.normal(size=(2, len(x)))
            models = [self.study.fit(x+i, z, y[i], degree) for i in range(2)]
            actual = self.study.apply(models, u, v)
            for i, endpoint in [(0, 0), (1, 7)]:
                design = np.column_stack((np.vander(x+i, degree+1), z))
                forecast = np.column_stack((np.vander(u, degree+1), v)) @ np.linalg.pinv(design) @ y[i]
                np.testing.assert_allclose(actual[endpoint], forecast, atol=1e-10)
            for n in range(8):
                a, b, w = models[n//4][0], models[n//2 % 2][1], models[n%2][2]
                expected = np.polyval(a[::-1], u)+w*(v-np.polyval(b[::-1], u))
                np.testing.assert_allclose(actual[n], expected, atol=1e-10)

    def test_invalid_or_collinear_inputs(self):
        x, z = self.density, self.signal
        for values in [(x, x**3, z), (x*0, x, z), (x, z, z[:-1]), (x, z*np.nan, z)]:
            with self.assertRaises(ValueError):
                self.study.fit(*values, 3)

    def test_held_out_truth_cannot_enter_calibration(self):
        x = self.rng.normal(size=(96, 2, 3, 3))
        fields = {}
        for width in self.study.WIDTHS:
            fields[width] = x.copy()
            fields[width+'/density'] = self.rng.normal(size=x.shape)
            fields[width+'/magnitude'] = self.rng.normal(size=x.shape)
        before = self.study.evaluate(fields, '/', 3)
        fields['sharp'][32:] *= 2
        after = self.study.evaluate(fields, '/', 3)
        np.testing.assert_array_equal(before[0], after[0])
        self.assertFalse(np.array_equal(before[1], after[1]))
