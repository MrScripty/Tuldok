"""Guard against a sign error, swapped coordinates or a lossy phase correction."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class EqualShift(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        # Keep native extensions loaded when the example module namespace is restored.
        import torch  # noqa: F401
        import safetensors.torch  # noqa: F401
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/p) for p in ('plume-jepa', 'plume-world/code')]
        with patch.object(sys, 'path', [*paths, *sys.path]), patch.dict(sys.modules):
            for name in ('simulate', 'jepa', 'equal_motion', 'fit_readouts', 'fit_constraints', 'constrained_readout'):
                sys.modules.pop(name, None)
            import equal_motion
            cls.motion = equal_motion

    def test_integer_shift_and_fixed_nyquist(self):
        np = self.motion.np
        offsets = np.array([0., 1., -2.])
        kernel = self.motion.kernel(offsets)
        # A two-pixel displacement is unambiguous even on the alternating component.
        np.testing.assert_allclose(kernel[0], np.eye(24), atol=1e-12)
        np.testing.assert_allclose(kernel[2], np.roll(np.eye(24), -2, axis=0), atol=1e-12)
        alternating = (-1.)**np.arange(24)
        np.testing.assert_allclose(kernel[1] @ alternating, alternating, atol=1e-12)
        wave = np.sin(2*np.pi*np.arange(24)/24)
        np.testing.assert_allclose(kernel[1] @ wave, np.roll(wave, 1), atol=1e-12)

    def test_subpixel_shift_preserves_mean_and_power_and_has_inverse(self):
        np = self.motion.np
        values = np.random.default_rng(82).normal(size=(3, 24))
        displacement = np.array([.03125, .43, -.1875])
        def shift(x, d):
            return (self.motion.kernel(d) @ x[..., None])[..., 0]
        moved = shift(values, displacement)
        np.testing.assert_allclose(moved.mean(1), values.mean(1), atol=1e-12)
        np.testing.assert_allclose(abs(np.fft.fft(moved)), abs(np.fft.fft(values)), atol=1e-12)
        np.testing.assert_allclose(shift(moved, -displacement), values, atol=1e-12)
