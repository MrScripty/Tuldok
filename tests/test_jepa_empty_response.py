"""Known response laws distinguish a persistent background from curvature."""
import importlib.util
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Requires NumPy')
class EmptyResponse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parents[1]/'examples/plume-jepa/empty_response.py'
        spec = importlib.util.spec_from_file_location(path.stem, path)
        cls.study = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.study)

    def test_affine_and_curved_responses(self):
        truth = np.ones((2, 3, 3))
        a = np.array([.25, .5])[:, None, None]
        full = truth+1
        affine = self.study.errors(full, truth, a*truth+1, a, a*truth)
        np.testing.assert_allclose(affine, [[1, 1], [4, 2], [1, 1], [4, 2]])
        curved = self.study.errors(full, 0*truth, a*truth+1, a, a*truth)
        np.testing.assert_allclose(curved, affine[[0, 2, 1, 3]])

    def test_interaction_split_and_negative_contributions(self):
        # Starting error 1, offset alone raises it to 2, remainder alone
        # reverses sign to -3, and together the residual is -2.
        base, offset, remainder, total = self.study.contributions(np.array([1., 2., 3., 2.]))
        self.assertEqual((base, offset, remainder, total), (1., 0., 1., 2.))
        self.assertEqual(self.study.contributions(np.array([1., 0., 1., 0.]))[1], -1.)

    def test_invalid_targets_do_not_enter_the_mean(self):
        x = np.ones((2, 3, 3))
        for bad in (x*0, x*np.nan):
            with self.assertRaises(ValueError):
                self.study.errors(x, x, x, .5, bad)
