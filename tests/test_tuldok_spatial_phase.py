"""Known periodic fields for the plume displacement controls."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class SpatialPhase(unittest.TestCase):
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
        import torch
        cls.np = numpy
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', paths+sys.path), patch.dict(sys.modules):
            for name in ('simulate', 'jepa', 'fit_readouts', 'fit_constraints', 'constrained_readout',
                         'spatial_phase', 'align_plumes', 'fixed_shift'):
                sys.modules.pop(name, None)
            import spatial_phase
            import align_plumes
            import fixed_shift
            cls.phase, cls.oracle, cls.fixed = spatial_phase, align_plumes, fixed_shift

    def test_offset_gain_and_roll_affect_distinct_components(self):
        np = self.np
        y = np.random.default_rng(5).normal(size=(1, 24, 24))
        y -= y.mean()
        for i, p in enumerate((y+1, y*2, np.roll(y, (2, -3), (1, 2)))):
            parts = self.phase.parts(p, y)[0]
            self.assertGreater(parts[3], 0)
            np.testing.assert_allclose(parts[:3], np.eye(3)[i]*parts[3], atol=1e-12)

    def test_fractional_displacement_across_periodic_boundary(self):
        np = self.np
        y, x = np.indices((24, 24))
        def field(dy, dx):
            return (3+np.sin((y-dy)*np.pi/12)+np.cos((x-dx)*np.pi/12))[None]
        excluded, before, integer, quarter, dy, dx = self.oracle.align(field(12.25, -2.5), field(0, 0))[0]
        self.assertEqual((dy, dx), (11.75, 2.5))
        self.assertGreater(before, integer)
        self.assertGreater(integer, 0)
        np.testing.assert_allclose([excluded, quarter], 0, atol=1e-12)

    def test_calibration_does_not_follow_reversed_motion(self):
        np = self.np
        row, column = np.indices((24, 24))
        y = (np.cos(row*np.pi/12)+np.sin(column*np.pi/12))[None]
        p = np.roll(y, (2, -3), (1, 2))
        i, j = self.fixed.calibrate(p, y)
        self.assertEqual((i, j), (40, 60))
        held = self.fixed.errors(y, p)
        self.assertTrue(np.all(held[:, i, j] > held[:, 48, 48]))
        np.testing.assert_allclose(held[:, 56, 36], 0, atol=1e-12)
