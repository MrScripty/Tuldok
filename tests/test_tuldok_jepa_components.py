"""Independent numerical checks for the frozen plume readouts."""
from importlib import metadata
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/plume-jepa'


class Components(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Requires CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Requires CPU PyTorch and SafeTensors.') from exc
        import numpy as np
        import torch
        cls.np, cls.torch = np, torch
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        with patch.object(sys, 'path', [str(EXAMPLE), *sys.path]), patch.dict(sys.modules):
            for name in ('verify_components', 'verify_teacher', 'verify', 'simulate', 'jepa'):
                sys.modules.pop(name, None)
            import verify_components
            import verify_teacher
            cls.teacher = verify_teacher
            from jepa import readout
            cls.check, cls.readout = verify_components, staticmethod(readout)

    def test_teacher_decision_requires_the_original_gap_and_every_deletion(self):
        metric = 'sharp_components'
        rows = [dict(seed=i, direct={metric: 4}, jepa={metric: 2}, radial={metric: value})
                for i, value in enumerate([2, 4, 5])]
        score = self.teacher.decision(rows, metric, 'radial')
        self.assertEqual(score['opposite_or_tied'], [0])
        self.assertEqual(score['failed_omissions'], [2])  # Exactly half is insufficient.
        self.assertFalse(score['passed'])
        rows[0]['radial'][metric] = 3
        self.assertTrue(self.teacher.decision(rows, metric, 'radial')['passed'])
        for row in rows:
            row['direct'][metric] = 1
        self.assertFalse(self.teacher.decision(rows, metric, 'radial')['passed'])

    def test_teacher_density_gap_closes_when_error_falls(self):
        metric = 'ordinary_field'
        rows = [dict(seed=i, direct={metric: 1}, jepa={metric: 5}, center={metric: 2})
                for i in range(3)]
        score = self.teacher.decision(rows, metric, 'center')
        self.assertEqual((score['gap'], score['closure']), (4, 3))
        self.assertTrue(score['passed'])

    def test_signed_components_wrap_both_axes(self):
        np = self.np
        impulse = np.zeros((1, 4, 5))
        impulse[0, 0, 0] = 2
        dx, dy = self.check.gradient(impulse)
        expected_x = np.zeros_like(impulse)
        expected_y = np.zeros_like(impulse)
        expected_x[0, 0, [1, -1]] = [-1, 1]
        expected_y[0, [1, -1], 0] = [-1, 1]
        np.testing.assert_array_equal(dx, expected_x)
        np.testing.assert_array_equal(dy, expected_y)

    def test_joint_numpy_solve_matches_separate_torch_readouts_for_correlated_features(self):
        np, torch = self.np, self.torch
        rng = np.random.default_rng(203)
        x = rng.standard_normal((4, 6, 5, 16))
        x[..., 7] = x[..., 0]
        density = rng.random((4, 6, 5)) + 5
        w = self.check.solve(x, density)
        dx, dy = self.check.gradient(density)
        for i, field in enumerate((density, np.hypot(dx, dy), dx, dy)):
            weights, bias = self.readout(torch.from_numpy(x).movedim(-1, 1), torch.from_numpy(field))
            self.check.close(w[:-1, i], weights.numpy())
            self.check.close(w[-1, i], bias.numpy())

    def test_reject_nonfinite_and_broadcast_forecasts(self):
        np = self.np
        with self.assertRaises(ValueError):
            self.check.close(np.ones((1, 3, 3)), np.ones((2, 3, 3)))
        with self.assertRaises(ValueError):
            self.check.close(np.nan, np.nan)
