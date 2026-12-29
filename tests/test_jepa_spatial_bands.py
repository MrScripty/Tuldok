"""Synthetic interventions at the wavelength boundary and asymmetric order checks."""
import importlib.util
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Requires NumPy.')
class SpatialBands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parents[1] / 'examples/plume-jepa/spatial_bands.py'
        spec = importlib.util.spec_from_file_location('bands', path)
        cls.bands = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.bands)

    def test_boundary_dc_and_radial_detail(self):
        x, y = np.indices((24, 24)) * (2*np.pi/24)
        broad = 3 + np.sin(6*x) + np.cos(3*x + 4*y)
        detail = np.cos(5*x + 5*y) + np.sin(7*y)
        np.testing.assert_allclose(self.bands.broad(broad+detail), broad, atol=1e-12)
        np.testing.assert_allclose(self.bands.broad(broad-detail), broad, atol=1e-12)

    def test_swap_precedes_non_linear_gradient(self):
        x, _ = np.indices((24, 24)) * (2*np.pi/24)
        a = np.sin(3*x)[None]
        b = np.sin(8*x)[None]
        targets = a+b
        cells = self.bands.cells(a, b, targets, 'via_density')
        self.assertLess(cells[1][0], 1e-12)
        self.assertAlmostEqual(cells[2][0], 1.)
        self.assertGreater(cells[0][0], .1)
        self.assertGreater(cells[3][0], .1)

    def test_both_orders_and_direction(self):
        # DD, DJ, JD, JJ specify donors in broad then fine order.
        a = np.array([[10, 9, 7, 4], [10, 9, 2, 4]], dtype=float)
        result = self.bands.contrasts(a, 'learned')
        self.assertEqual(result['selected_first'], 5.5)
        self.assertEqual(result['selected_second'], 5)
        self.assertEqual(result['other_first'], 1)
        self.assertEqual(result['other_second'], .5)
        self.assertEqual(result['other_adverse'], 1)
        self.assertTrue(result['selected_pass'])
        self.assertFalse(self.bands.contrasts(a[:1], 'learned')['selected_pass'])
        self.assertFalse(self.bands.contrasts(a, 'density')['selected_pass'])
        self.assertEqual(result, self.bands.contrasts(a[:, ::-1], 'density'))

    def test_constant_offset_has_no_gradient_effect(self):
        y, _ = np.indices((24, 24))
        x = np.sin(y*np.pi/6)[None]
        for part in ('mean', 'pattern'):
            result = self.bands.cells(x, x+5, x, 'via_density', part)
            np.testing.assert_allclose(result, 0, atol=1e-12)
        result = self.bands.cells(x, 2*x+5, x, 'via_density', 'mean')
        np.testing.assert_array_equal(result[[1, 2]], result[[3, 0]])
        result = self.bands.cells(x, x+5, x, 'learned', 'mean')
        self.assertAlmostEqual(result[1][0], 0)
        self.assertAlmostEqual(result[2][0], result[3][0])

    def test_bad_inputs(self):
        x = np.ones((2, 24, 24))
        for invalid in (x[:1], x*np.nan, x*0):
            with self.assertRaises(ValueError):
                self.bands.cells(x, x, invalid, 'learned')
