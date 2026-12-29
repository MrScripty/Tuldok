"""Observed mass comes from the available frame. Corrections use no target pixels."""
from importlib import metadata
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1]/'examples/plume-jepa'


class PlumeScale(unittest.TestCase):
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
        with patch.object(sys, 'path', [str(EXAMPLE), str(EXAMPLE.parent/'plume-world/code'), *sys.path]), patch.dict(sys.modules):
            for name in ('prepare', 'simulate', 'jepa', 'fit_readouts', 'readout_data', 'prepare_readouts',
                         'scale_probe', 'scale_score', 'prepare_scale', 'verify', 'verify_readouts',
                         'verify_scale', 'scale_projection'):
                sys.modules.pop(name, None)
            import prepare_scale
            import scale_probe
            import scale_score
            import scale_projection
            import verify_scale
            cls.prep, cls.fit, cls.score = prepare_scale, scale_probe, scale_score
            cls.project, cls.check = scale_projection, verify_scale

    def test_modes_and_mass(self):
        x = self.torch.tensor([[[1., 1.]], [[4., 4.]]])
        for i, mode in enumerate(('raw', 'input', 'target', 'both')):
            a, b = self.fit.scales(x, mode)
            self.assertEqual(a.flatten().tolist(), [32, 8] if i & 1 else [1, 1])
            self.assertEqual(b.flatten().tolist(), [32, 8] if i & 2 else [1, 1])
        with self.assertRaises(ValueError):
            self.fit.scales(x*0, 'both')

    def test_signed_and_nonnegative_corrections(self):
        import numpy as np
        field = np.array([[[3., 2.], [-1., 0.]]])
        fixed = self.project.corrections(field, np.full_like(field, .5))
        np.testing.assert_array_equal(fixed['simplex'], [[[1.5, .5], [0., 0.]]])
        np.testing.assert_array_equal(fixed['mean'], field-.5)
        with self.assertRaises(ValueError):
            self.project.project(field.reshape(1, -1), np.zeros((1, 1)))

    def test_decomposition_matches_independent_projection_even_at_zero_error(self):
        import numpy as np
        truth = self.torch.tensor([[[1., 3.], [0., 1.]]], dtype=self.torch.float64)
        for pred in (truth, truth+2, truth*3, truth.flip(-1)):
            parts = self.score.components(pred, truth)
            alt = self.check.scores(pred.numpy(), truth.numpy())
            for name in parts:
                np.testing.assert_allclose(parts[name].numpy(), alt[name], atol=1e-12)

    def test_four_conditions_reference_one_fit_without_test_access(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'study'
            self.prep.generate(root, False)
            bench = json.loads((root/'project/benchmarks/test.json').read_bytes())
            self.assertEqual(len(bench['subjects']), 96)
            recipes = list((root/'project/recipes').glob('*.json'))
            self.assertEqual(len(recipes), 24)
            for recipe in recipes:
                cfg = json.loads(recipe.read_bytes())['run']
                self.assertEqual({v['output'] for v in cfg['inputs'].values()}, {'train', 'validation'})
                args = {s['argument'] for s in bench['subjects'] if s['recipe'] == 'recipes/'+recipe.stem}
                self.assertEqual(args, {'{recipe}/'+m+'.safetensors' for m in ('raw', 'input', 'target', 'both')})
