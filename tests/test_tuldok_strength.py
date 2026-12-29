"""Small, independent controls for the steering intervention and its verifier."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class SteeringStrength(unittest.TestCase):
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
        from tuldok_log import probes
        cls.np, cls.torch = numpy, torch
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', paths+sys.path), patch.dict(sys.modules, pinned_probes=probes):
            for name in ('simulate', 'jepa', 'verify', 'verify_readouts', 'prepare_readouts',
                         'spatial_access', 'verify_strength', 'command_strength', 'response_scale'):
                sys.modules.pop(name, None)
            import simulate
            import command_strength
            import response_scale
            import verify_strength
            cls.simulator, cls.command = simulate, command_strength
            cls.scale, cls.verify = response_scale, verify_strength

    def test_inflow_uses_velocity_of_source_in_both_directions(self):
        np = self.np
        rng = np.random.default_rng(14)
        field = rng.uniform(0, 2, (2, 3, 24, 24))
        command = rng.uniform(-.2, .2, (*field.shape, 2))
        actual = self.verify.advance(field, command)
        np.testing.assert_allclose(actual, self.simulator.step(field, command), atol=1e-14, rtol=0)
        np.testing.assert_allclose(actual.sum((-2, -1)), field.sum((-2, -1)))

    def test_half_branch_separation_in_command_coordinates(self):
        np = self.np
        pair = np.zeros((2, 24, 24))
        pair[0, 22, 3] = pair[1, 2, 21] = 1
        direction = np.array([0., 1.])
        expected = [-2., -3., 1.]
        np.testing.assert_allclose(self.command.position(self.torch.tensor(pair), direction), expected)
        measured = self.verify.motion(pair[None], direction[None])
        np.testing.assert_allclose(np.ravel(measured), expected)

    def test_equal_length_amplifies_a_misdirected_response(self):
        # True (1, 0), predicted (.36, .48). The original length is already optimal.
        np = self.np
        prediction = np.array([.36, .48])
        truth = np.array([1., 0.])
        error = ((prediction-truth)**2).sum()
        result = self.scale.diagnostic(1., prediction@truth, error)
        np.testing.assert_allclose(result, [.6, .6, .64, .8])
        with self.assertRaises(ValueError):
            self.scale.diagnostic(1., 0., 1.)
