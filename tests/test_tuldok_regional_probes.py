"""Partition whole-field paired errors without changing the denominator."""
import importlib.metadata
import json
import unittest


class RegionProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not importlib.metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU-only torch.')
        except importlib.metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Install CPU PyTorch.') from exc
        import torch
        from tuldok_log import probes
        cls.t, cls.probes = torch, probes

    def test_zero_target_region_still_contributes_and_gaps_stay_absent(self):
        t = self.t
        truth = t.tensor([[2., 0., 0.], [0., 0., 2.]], dtype=t.bfloat16)
        pred = t.tensor([[1., 2., 0.], [1., -2., 4.]], requires_grad=True)
        labels = t.tensor([7, 0, 7])
        row = self.probes.paired_error(pred, truth, regions=labels)
        self.assertEqual(row['regions'], [
            dict(region=0, sites=1, signal=0., shared=0., response=1., total=1.),
            dict(region=7, sites=2, signal=.5, shared=.25, response=.5, total=.75),
        ])
        json.dumps(row, allow_nan=False)
        self.assertTrue(pred.requires_grad)
        del row['regions']
        self.assertEqual(row, self.probes.paired_error(pred, truth))

    def test_random_noncontiguous_and_tiny_fields_match_masked_sum_oracle(self):
        t = self.t
        g = t.Generator().manual_seed(71)
        x, y = t.randn(2, 2, 5, 7, generator=g, dtype=t.float64).transpose(2, 3)
        labels = t.randint(0, 16, (5, 7), generator=g).T
        for scale in (1., 1e-280, 1e280):
            row = self.probes.paired_error(x*scale, y*scale, regions=labels)
            self.assertEqual([r['region'] for r in row['regions']], sorted(set(labels.flatten().tolist())))
            for k in ('sites', 'shared', 'response', 'total'):
                self.assertAlmostEqual(sum(r[k] for r in row['regions']), row[k])
            for part in row['regions']:
                mask = labels == part['region']
                self.assertAlmostEqual(part['total'], float(((x-y)[:, mask]**2).sum()/(y*y).sum()))
                self.assertAlmostEqual(part['signal'], float(((y[1]-y[0])[mask]**2).sum()/(2*(y*y).sum())))
                self.assertAlmostEqual(part['shared'] + part['response'], part['total'])

    def test_no_broadcast_float_labels_or_unbounded_regions(self):
        t = self.t
        x = t.ones(2, 3)
        for bad in ([0, 1, 2], t.arange(3)[None], t.ones(3), t.ones(3, dtype=t.bool),
                    t.tensor([0, -1, 1]), t.tensor([0, 1, 16]), t.arange(3).to_sparse(),
                    t.empty(3, dtype=t.int64, device='meta')):
            with self.assertRaisesRegex(ValueError, 'region'):
                self.probes.paired_error(x, x, regions=bad)
