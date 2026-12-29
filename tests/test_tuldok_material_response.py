"""Small amount controls, including an independent check of the contrast signs."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class MaterialResponse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        import numpy
        import safetensors.torch
        import torch
        cls.np, cls.t = numpy, torch
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', paths+sys.path), patch.dict(sys.modules):
            for module in ('simulate', 'jepa', 'verify', 'verify_readouts', 'spatial_access',
                           'material_response', 'verify_material_response'):
                sys.modules.pop(module, None)
            import material_response
            import verify_material_response
            cls.study, cls.verify = material_response, verify_material_response

    def test_swap_totals_while_preserving_each_profile_at_observation(self):
        np = self.np
        sharp = np.array([[[1., 0.]], [[0., 2.]]])
        wide = np.array([[[2., 1.]], [[3., 5.]]])
        cells = {(s, a): x for s, a, x, _ in self.study.cross(sharp, wide)}
        np.testing.assert_array_equal(cells['sharp', 'low'], sharp)
        np.testing.assert_array_equal(cells['ordinary', 'high'], wide)
        np.testing.assert_array_equal(cells['sharp', 'high'], [[[3., 0.]], [[0., 8.]]])
        np.testing.assert_allclose(cells['ordinary', 'low'], [[[2/3, 1/3]], [[.75, 1.25]]])
        for low in [wide, sharp*0]:
            with self.assertRaises(ValueError):
                list(self.study.cross(low, wide))

    def test_secondary_denominator_can_change_the_order(self):
        np = self.np
        rows = np.ones((4, 1, 8))
        rows[:, 0, 2] = [8, 2, 1, 2]
        rows[:, 0, 3] = [6, 5, 4, 2]
        rows[:, 0, 6] = rows[:, 0, 3]+1
        result = self.verify.decompose(rows, 'common')
        self.assertEqual(result['sharp_amount'], .5)
        self.assertEqual(result['ordinary_amount'], 1.)
        self.assertEqual(result['interaction'], -.5)
        self.assertEqual(result['interaction_simulator'], 0.)
        self.assertEqual(self.verify.decompose(rows, 'own')['sharp_amount'], 5/8-2)
        rows[0, 0, 5] += 1
        rows[0, 0, 6] += 1
        with self.assertRaises(AssertionError):
            self.verify.decompose(rows, 'common')

    def test_empty_intervention_can_remove_or_add_error(self):
        t = self.t
        y = t.tensor([[[[3.]], [[1.]]]])
        z = t.tensor([[[2.]]])
        for value, raw, corrected in [(3., 4., 0.), (1., 0., 4.)]:
            score = self.study.terms(t.tensor([[[value]]]), z, y)
            self.assertEqual(score.tolist(), [[5., raw, corrected, 4., 4*value, 4.]])

    def test_simulation_recomputed_after_scaling(self):
        _, panel = self.study.panel([83_000_042])
        _, native, _ = panel['sharp', 'low']
        _, altered, multiplier = panel['sharp', 'high']
        self.assertGreater((altered-native*multiplier.item()).abs().max().item(), .001)
