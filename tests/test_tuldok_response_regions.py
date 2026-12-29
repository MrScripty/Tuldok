"""Small controls for the spatial interpretation of the paired error."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class ResponseRegions(unittest.TestCase):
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
        cls.np, cls.t = numpy, torch
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', paths+sys.path), patch.dict(sys.modules, region_probes=probes):
            for name in ('simulate', 'jepa', 'verify', 'verify_readouts', 'prepare_readouts',
                         'spatial_access', 'verify_regions', 'response_regions'):
                sys.modules.pop(name, None)
            import response_regions
            import verify_regions
            cls.study, cls.verify = response_regions, verify_regions

    def test_either_future_can_define_a_front_including_across_a_seam(self):
        pair = self.t.zeros(2, 24, 24, dtype=self.t.float64)
        pair[0, 0, 0] = 1
        pair[1, 4, 4] = .01
        labels = self.study.partition(pair, .5)
        self.assertEqual(labels[23, 0].item(), 0)
        self.assertEqual(labels[4, 3].item(), 0)
        self.assertEqual(labels[4, 4].item(), 1)
        self.assertEqual(labels[23, 23].item(), 2)
        self.assertEqual(labels.flatten().bincount().tolist(), [8, 2, 566])
        oracle = self.verify.masks(pair[None].numpy(), .5)
        self.np.testing.assert_array_equal(labels.numpy(), oracle[0].argmax(0))

    def test_optimum_preserves_midpoint_and_cannot_reverse_or_create_a_response(self):
        truth = self.t.tensor([[2., 0.], [0., 2.]])
        for pred in (truth.flip(0), truth*0+1.5):
            best = self.study.optimal(pred, truth)
            self.t.testing.assert_close(best[0], best[1])
            self.t.testing.assert_close(best.mean(0), pred.mean(0))
        self.t.testing.assert_close(self.study.optimal(truth/2+1, truth), truth+.5)

    def test_signal_fraction_must_be_applied_within_each_case(self):
        # Gap of one on a 90% front case, zero on a 10% case.
        direct = self.np.zeros((2, 3, 4))
        direct[:, :, 0] = 1
        direct[:, :, 1] = [[9, 1, 0], [1, 9, 0]]
        jepa = direct.copy()
        jepa[0, :, 3] = [.75, .25, 0]
        row = self.verify.contrasts(direct, jepa)
        self.assertAlmostEqual(row['majority'], .125)
        self.assertAlmostEqual(row['enrichment'], -.075)
        self.assertAlmostEqual(row['front_area'], 1/3)
