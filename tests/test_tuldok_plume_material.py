"""The new panels must change the assigned total without rotating the initial density profile."""
from importlib import metadata
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/plume-jepa'


class Material(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Requires CPU PyTorch and SafeTensors.') from exc
        import torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE.parent/'plume-world/code'), *sys.path]), patch.dict(sys.modules):
            for name in ('prepare', 'simulate', 'jepa', 'fit_readouts', 'readout_data', 'verify', 'prepare_readouts',
                         'field_errors', 'verify_readouts', 'prepare_material', 'verify_material', 'material_data', 'fit_material'):
                sys.modules.pop(name, None)
            import field_errors
            cls.fields = field_errors
            import material_data
            import prepare_material
            import verify_material
            cls.data, cls.prep, cls.checker = material_data, prepare_material, verify_material

    def test_new_totals_preserve_shapes_and_reject_crossed_labels(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.data.make(root, True)
            self.assertLess(self.checker.verify_training(root, True), 1)
            for shape in ('wide', 'narrow'):
                with np.load(root/'train'/f'{shape}-wide.npz') as full, np.load(root/'train'/f'{shape}-narrow.npz') as low:
                    a, b = (v['frames'][:, 0, 0] for v in (full, low))
                    np.testing.assert_allclose(a, b/b.max((1, 2), keepdims=True)*a.max((1, 2), keepdims=True),
                                               atol=1e-6, rtol=0)
                    np.testing.assert_array_equal(full['actions'], low['actions'])
            (root/'train/narrow-wide.npz').write_bytes((root/'train/wide-wide.npz').read_bytes())
            with self.assertRaises(AssertionError):
                self.checker.verify_training(root, True)

    def test_design_crosses_all_cells(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'study'
            self.prep.generate(root, False)
            test = json.loads((root/'project/benchmarks/test.json').read_bytes())
            settings = [json.loads((root/'project'/(s['recipe']+'.json')).read_bytes())['run']['settings']
                        for s in test['subjects']]
            self.assertEqual(len(settings), 96)
            self.assertEqual({(c['seed'], c['objective'], c['geometry'], c['amount']) for c in settings},
                             {(s, arm, g, m) for s in self.checker.SEEDS for arm in ('direct', 'jepa')
                              for g in ('wide', 'narrow') for m in ('wide', 'narrow')})

    def test_geometry_and_amount_contrasts_keep_their_sign(self):
        rows = []
        for i in range(12):
            row = {}
            for key, delta in [('wide-wide', 1), ('narrow-wide', 2), ('wide-narrow', 5), ('narrow-narrow', 7+i)]:
                row[key] = dict(jepa=dict(sharp=dict(change=delta)), direct=dict(sharp=dict(change=1)))
            rows.append(row)
        report = self.checker.effects(rows, 'sharp')
        self.assertEqual(report['geometry_at_wide']['mean'], 1)
        self.assertEqual(report['amount_at_wide']['mean'], 4)
        self.assertEqual(report['interaction']['by_seed'], list(range(1, 13)))

    def test_perfect_offset_contrast_and_spatial_error(self):
        import numpy as np
        truth = np.array([[[0., 0.], [2., 2.]]])
        for i, delta in enumerate((1., truth-1., np.array([[1., -1.], [1., -1.]]))):
            total, *parts = self.fields.decompose(truth+delta, truth)
            self.assertAlmostEqual(total, 2**-.5)
            self.assertAlmostEqual(parts[i], total)
        self.assertEqual(self.fields.decompose(truth, truth), [0.]*4)

    def test_correlation_is_invariant_to_positive_scale_and_offset(self):
        import numpy as np
        truth = np.array([[[0., 0.], [2., 2.]]])
        self.assertEqual(self.fields.alignment(3*truth+1, truth), (1., 3., 0.))
        self.assertEqual(self.fields.alignment(-truth, truth), (-1., -1., 0.))
        self.assertEqual(self.fields.alignment(truth.transpose(0, 2, 1), truth), (0., 0., .5))
        with self.assertRaisesRegex(ValueError, 'nonconstant'):
            self.fields.alignment(0*truth, truth)
