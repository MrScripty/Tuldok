"""Check the attribution rule independently on known eight-cell designs."""
import importlib.util
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Requires NumPy.')
class Panels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1]/'examples/plume-jepa/panel_effects.py'
        spec = importlib.util.spec_from_file_location('panel_effects', path)
        cls.effects = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.effects)

    def test_order_averaging_divides_interactions_between_participants(self):
        f, c, t = np.indices((2, 2, 2))
        effects = list(self.effects.decompose(10*f + c - t + 4*c*t + 6*f*c*t))
        self.assertEqual([e['factor'] for e in effects], ['fits', 'calibration', 'test'])
        np.testing.assert_allclose([e['contribution'] for e in effects], [12, 5, 3])
        self.assertEqual([e['dominant'] for e in effects], [True, False, False])

    def test_large_average_with_one_reversal_fails(self):
        f, c, t = np.indices((2, 2, 2))
        effect = next(self.effects.decompose(10*f - 12*f*c*t + 3*c + t))
        self.assertGreater(effect['contribution'], effect['contrast']/2)
        self.assertEqual(effect['smallest'], -2)
        self.assertFalse(effect['dominant'])

    def test_half_is_insufficient_and_missing_cells_refused(self):
        f, c, t = np.indices((2, 2, 2))
        self.assertFalse(any(e['dominant'] for e in self.effects.decompose(f+c)))
        for values in (f[0], np.full(f.shape, np.nan)):
            with self.assertRaises(ValueError):
                list(self.effects.decompose(values))
