"""Controls that distinguish empty response removal from spatial and family shuffles."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class EmptyResponse(unittest.TestCase):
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
        cls.t, cls.np = torch, numpy
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', paths+sys.path), patch.dict(sys.modules):
            for name in ('simulate', 'jepa', 'verify', 'verify_readouts', 'prepare_readouts',
                         'spatial_access', 'verify_empty', 'empty_input'):
                sys.modules.pop(name, None)
            import empty_input
            import verify_empty
            cls.study, cls.verify = empty_input, verify_empty

    def test_exact_artifact_is_removed_only_when_identity_and_location_match(self):
        t = self.t
        y = t.zeros(3, 2, 24, 24, dtype=t.float64)
        y[:, 0, 0, 0] = y[:, 1, 2, 2] = 1
        z = t.zeros_like(y)
        z[:, 0, 7, 7] = t.tensor([1., 2., 3.])
        z[:, 1, 7, 7] = -z[:, 0, 7, 7]
        p = y+z
        groups = self.study.masks(y)
        scores = self.study.scores(p, z+8., y, groups)
        # A common offset cancels. The last family uses the first for the next control.
        self.np.testing.assert_allclose(scores[:, 2], [[1, 2, 1, 0, 2, 1],
                                                     [4, 8, 4, 0, 8, 1],
                                                     [9, 18, 9, 0, 18, 4]])
        oracle = self.verify.reference(p.numpy(), z.numpy()+8., y.numpy(), self.verify.regions(y.numpy()))
        self.np.testing.assert_allclose(scores.numpy(), oracle)
        self.np.testing.assert_array_equal(scores[:, :2].numpy(), 0.)

    def test_nonzero_empty_response_can_hurt_a_correct_prediction(self):
        t = self.t
        g = t.Generator().manual_seed(42)
        y, z = t.rand((2, 3, 2, 24, 24), dtype=t.float64, generator=g)
        scores = self.study.scores(y, z, y, self.study.masks(y)).sum(1)
        self.assertTrue((scores[:, 0] > 0).all())
        self.assertTrue((scores[:, 2] == 0).all())
        t.testing.assert_close(scores[:, 3], scores[:, 0])
