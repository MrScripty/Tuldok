"""Known displacements for the plume direction experiment."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class Motion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
            metadata.version('numpy')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        import torch
        import numpy
        cls.t, cls.np = torch, numpy
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', paths+sys.path), patch.dict(sys.modules):
            for key in ('jepa', 'simulate', 'constrained_readout', 'fit_readouts', 'fit_constraints', 'command_motion'):
                sys.modules.pop(key, None)
            import command_motion
            cls.motion = command_motion

    def test_known_lag_and_reversed_control(self):
        np = self.np
        u = self.t.zeros(2, 8, 24, 24, 2)
        u[0, :, :, :, 0] = .125
        u[1] = -u[0]
        along, across = self.motion.directions(u)
        np.testing.assert_array_equal(along, [[1, 0], [-1, 0]])
        np.testing.assert_array_equal(across, [[0, 1], [0, -1]])
        row, column = np.indices((24, 24))
        def scene(dx):
            return 2+np.cos(row*np.pi/12)+np.sin((column-dx)*np.pi/12)
        p = np.stack([scene(0), scene(0)])
        y = np.stack([scene(.25), scene(-.25)])
        self.assertEqual(self.motion.calibrate(p, y, along), .25)
        self.assertEqual(self.motion.calibrate(p, y, -along), -.25)
        self.assertEqual(self.motion.calibrate(p, y, across), 0)
        aligned = self.motion.translate(np.fft.fft2(p), along*.25)
        np.testing.assert_allclose(aligned, y, atol=1e-12)
        self.assertTrue((self.motion.error(aligned, y[::-1]) > self.motion.error(p, y[::-1])).all())

    def test_nyquist_and_mean_are_preserved(self):
        np = self.np
        row, column = np.indices((24, 24))
        p = np.array([(-1.)**column+2*(-1.)**row+4])
        shifted = self.motion.translate(np.fft.fft2(p), np.array([[.5, .25]]))
        np.testing.assert_allclose(shifted, p, atol=1e-12)
        self.assertEqual(self.motion.calibrate(p, p, np.zeros((1, 2))), 0)
