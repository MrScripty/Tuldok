"""Check which information the frozen plume probes can use and how paired errors are counted."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1]/'examples/plume-jepa'


class DensityDecoding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Requires CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Requires PyTorch and SafeTensors.') from exc
        import torch
        cls.torch = torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE.parent/'plume-world/code'), *sys.path]), patch.dict(sys.modules):
            for name in ('prepare', 'simulate', 'jepa', 'prepare_readouts', 'readout_data', 'verify',
                         'verify_readouts', 'spatial_access', 'decode_density', 'command_response', 'scale_response'):
                sys.modules.pop(name, None)
            import decode_density
            import command_response
            import scale_response
            cls.scale = scale_response
            cls.probe, cls.analysis = decode_density, command_response

    def test_unique_cross_terms_and_free_intercept(self):
        import numpy as np
        x = np.array([[1., 2.], [3., 5.], [0., 4.], [-3., 2.]])
        design = self.probe.expand(x)
        np.testing.assert_array_equal(design[0], [1, 2, 1, 2, 4])
        w = self.probe.ridge(design, x[:, 0]*x[:, 1])
        np.testing.assert_allclose(w, self.probe.ridge(design, x[:, 0]*x[:, 1], True), atol=1e-10)
        np.testing.assert_allclose(self.analysis.predict(x, w), design@w[:-1]+w[-1])
        np.testing.assert_allclose(self.probe.ridge(design, np.full(len(x), 7.)), [0, 0, 0, 0, 0, 7])

    def test_original_forward_and_no_gradients(self):
        torch = self.torch
        model = self.probe.JEPA(16).eval().requires_grad_(False)
        x = torch.ones(2, 24, 24)
        actions = torch.rand(2, 8, 24, 24, 2)
        layers = self.probe.activations(model, x, actions)
        self.assertEqual(layers['before'].shape, (1152, 16))
        expected = model(x, actions, True).movedim(1, -1).reshape(-1, 16).double()
        self.assertTrue(torch.equal(torch.from_numpy(layers['after']), expected))
        self.assertTrue(all(p.grad is None for p in model.parameters()))

    def test_shared_shift_ignored_commands_and_reversed_response(self):
        import numpy as np
        truth = np.array([1., 3.]).reshape(2, 1, 1)
        for prediction, expected in [(truth+1, [.2, 0, 1]), (truth*0+2, [0, .2, 0]), (truth[::-1], [0, .8, -1])]:
            np.testing.assert_allclose(np.ravel(self.analysis.response(prediction, truth)), expected)
        with self.assertRaises(ValueError):
            self.analysis.response(truth[:1], truth[:1])
        with self.assertRaises(ValueError):
            self.analysis.response(truth, truth*0+1)

    def test_difference_of_paired_gaps_has_one_vote_per_seed(self):
        import numpy as np
        rows = {}
        for seed in (1, 2, 3):
            for arm, change in [('direct', 1), ('jepa', seed)]:
                for name, value in [('affine', 7.), ('quadratic', 7.-change)]:
                    rows[f'{arm}-s{seed}/after/{name}/sharp/density'] = np.full((64, 2), value)
        result = self.probe.contrast(rows, (1, 2, 3))
        self.assertEqual(result['changes'], [0., -1., -2.])
        self.assertAlmostEqual(result['high'], -1+4.3026527297/3**.5)

    def test_calibration_multiplier_preserves_midpoints_and_uses_no_test_label(self):
        import numpy as np
        y = np.array([1., 3., 1., 5.]).reshape(2, 2, 1, 1)
        estimate = self.scale.rescale(y, .5)
        multiplier = self.scale.factor(estimate, y)
        self.assertAlmostEqual(multiplier, 2.)
        self.assertEqual(self.scale.factor(estimate[:, ::-1], y), 0.)
        with self.assertRaises(ValueError):
            self.scale.factor(self.scale.rescale(y, 0.), y)
        np.testing.assert_allclose(self.scale.rescale(estimate, multiplier), y)
        test = np.array([4., 8.]).reshape(1, 2, 1, 1)
        np.testing.assert_allclose(self.scale.rescale(test, multiplier).ravel(), [2., 10.])

    def test_orthogonal_mismatch_can_grow_as_gain_improves(self):
        import numpy as np
        truth = np.zeros((1, 2, 24, 24))
        truth[0, :, 0, 0] = [3., 1.]
        p = self.scale.rescale(truth, .5)
        p[0, :, 1, 0] = [.25, -.25]
        before = self.scale.metrics(p, truth)
        after = self.scale.metrics(self.scale.rescale(p, 2.), truth)
        self.assertAlmostEqual(after[3].item(), 0.)
        self.assertAlmostEqual(after[4].item(), 4*before[4].item())
        self.assertAlmostEqual(after[5].item(), 1.)
