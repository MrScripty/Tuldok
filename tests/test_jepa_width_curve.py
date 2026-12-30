"""Check the physical controls and counting unit of the frozen width study."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class Widths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            for name in ('numpy', 'safetensors', 'torch'):
                metadata.version(name)
        except metadata.PackageNotFoundError:
            raise unittest.SkipTest('Requires the PyTorch study environment.')
        import numpy
        import torch  # noqa: F401

        examples = Path(__file__).resolve().parents[1]/'examples'
        roots = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', roots+sys.path), patch.dict(sys.modules):
            for name in ('width_curve', 'simulate', 'material_response', 'jepa', 'spatial_bands'):
                sys.modules.pop(name, None)
            import width_curve

        cls.study, cls.np = width_curve, numpy

    def test_mass_and_proportions_follow_labels_even_with_reordered_generator(self):
        np = self.np
        cross = self.study.cross
        with patch.object(self.study, 'cross', lambda a, b: reversed(list(cross(a, b)))):
            panel = {name: (x, u) for name, x, u in self.study.cases([13, 27])}
        self.assertEqual(tuple(panel), self.study.CONDITIONS)
        for key, shape, mass in [('ordinary-low', '1.0', '0.5'), ('sharp-high', '0.5', '1.0')]:
            x, u = panel[key]
            y, v = panel[shape]
            np.testing.assert_array_equal(u, v)
            np.testing.assert_allclose(x.sum((1, 2)), panel[mass][0].sum((1, 2)))
            np.testing.assert_allclose(x/x.max((1, 2), keepdims=True), y/y.max((1, 2), keepdims=True))

    def test_commands_stay_together_and_ties_do_not_count(self):
        gap = self.np.ones((12, 2, 4, 2))
        gap[:, 0, :, 0] = -3
        gap[:, 0, 1, 0] = -1
        gap[:6, 0, 2] = 1
        gap[:, 1, 3] = -1
        # At least four of the six favorable seeds are necessary for case 2.
        self.np.testing.assert_array_equal(self.study.support(gap), [924, 0, 262, 0])
        for invalid in (gap[:11], gap[..., :1], gap*self.np.nan):
            with self.assertRaises(ValueError):
                self.study.support(invalid)

    def test_reused_ids_or_fields_are_rejected(self):
        from hashlib import sha256
        density, _ = self.study.setup(17, .625)
        digest = sha256(density.astype('f4').tobytes()).hexdigest()
        for old in ({'train': {'17': 'other'}}, {'calibration': {'18': digest}}):
            with self.assertRaises(ValueError):
                self.study.check_fresh([17], old)
