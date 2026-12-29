"""Field constraints use the observed frame. The unobserved sink changes only the target."""
from importlib import metadata
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1]/'examples/plume-jepa'


class Constraints(unittest.TestCase):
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
                         'fit_constraints', 'constrained_readout', 'constraint_data', 'prepare_constraints',
                         'verify', 'verify_readouts', 'verify_constraints', 'check_physics', 'add_physics'):
                sys.modules.pop(name, None)
            import add_physics
            cls.extension = add_physics
            import constraint_data
            import constrained_readout
            import prepare_constraints
            import verify_constraints
            import check_physics
            cls.data, cls.scoring, cls.prep = constraint_data, constrained_readout, prepare_constraints
            cls.audit, cls.physics = verify_constraints, check_physics

    def test_clipping_shifting_and_projection_are_distinct(self):
        torch = self.torch
        field = torch.tensor([[[3., 2.], [0., -1.]]], dtype=torch.float64)
        observed = torch.full_like(field, .5)
        expected = dict(positive=[3., 2., 0., 0.], mass=[2.5, 1.5, -.5, -1.5], joint=[1.5, .5, 0., 0.])
        for mode, values in expected.items():
            self.assertEqual(self.scoring.project(field, observed, mode).flatten().tolist(), values)
        with self.assertRaises(ValueError):
            self.scoring.project(field, 0*observed, 'joint')

    def test_joint_projection_matches_scalar_search_and_cannot_increase_distance_to_feasible_field(self):
        import numpy as np
        rng = np.random.default_rng(34)
        y = rng.uniform(size=(15, 7, 5))
        x = rng.normal(size=y.shape)
        corrected = self.scoring.project(self.torch.from_numpy(x), self.torch.from_numpy(y), 'joint').numpy()
        reference = self.audit.roots(x, y.sum((1, 2), keepdims=True))
        np.testing.assert_allclose(corrected, reference, atol=1e-12)
        self.assertTrue((((corrected-y)**2).sum((1, 2)) <= ((x-y)**2).sum((1, 2))).all())
        self.assertAlmostEqual(self.physics.measure(corrected, y)[1], 0.)

    def test_future_sink_is_invisible_at_prediction(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.data.build(root, True)
            with np.load(root/'test.npz') as panel:
                np.testing.assert_array_equal(panel['sharp'][:, :, 0], panel['sink'][:, :, 0])
                np.testing.assert_array_equal(.75*panel['sharp'][:, :, 1], panel['sink'][:, :, 1])

    def test_evaluator_change_does_not_enter_recipe(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'study'
            self.prep.generate(root, False)
            benchmark = json.loads((root/'project/benchmarks/test.json').read_bytes())
            self.assertIn('constrained_readout.py', benchmark['run']['sources'])
            self.assertEqual(len(benchmark['subjects']), 120)
            recipes = list((root/'project/recipes').glob('*.json'))
            self.assertEqual(len(recipes), 24)
            for path in recipes:
                run = json.loads(path.read_bytes())['run']
                self.assertNotIn('constrained_readout.py', run['sources'])
                self.assertEqual({v['output'] for v in run['inputs'].values()}, {'train', 'validation'})

    def test_extra_diagnostics_only_change_the_evaluator(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/"study"
            self.prep.generate(root, True)
            benchmark = root/'project/benchmarks/test.json'
            before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file() and p != benchmark}
            self.extension.extend(root)
            doc = json.loads(benchmark.read_bytes())
            self.assertEqual(len(doc['metrics']), 15)
            self.assertIn('score_physics.py', doc['run']['sources'])
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            with self.assertRaises(ValueError):
                self.extension.extend(root)
