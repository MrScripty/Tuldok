"""Exercise command ablation and paired omission logic with a small in-memory study."""
import csv
from importlib.util import find_spec
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


@unittest.skipUnless(all(find_spec(p) for p in ('torch', 'numpy', 'safetensors')), 'Requires CPU study packages.')
class CommandAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import safetensors.torch  # noqa: F401
        import torch  # noqa: F401
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', [*paths, *sys.path]), patch.dict(sys.modules):
            for name in ('command_access', 'fit_readouts', 'simulate', 'jepa'):
                sys.modules.pop(name, None)
            import command_access
            cls.study = command_access

    def test_command_controls_keep_families_separate(self):
        import numpy as np
        import torch
        frames = np.zeros((2, 2, 2, 8, 8), dtype='f4')
        frames[1] = 1
        commands = np.zeros((2, 2, 8, 8, 8, 2), dtype='f4')
        commands[:, 1] = 0.25
        panel = dict(ordinary=frames, actions=commands)
        with torch.random.fork_rng(devices=[]), torch.no_grad():
            torch.random.default_generator.manual_seed(70)
            model = self.study.JEPA(16).eval()
            (context, zero, pooled, forecast), _ = self.study.features(model, panel, 'ordinary')
            for source in context, zero, pooled:
                torch.testing.assert_close(source[::2], source[1::2])
            torch.testing.assert_close(pooled[::2], (forecast[::2]+forecast[1::2])/2)
            torch.testing.assert_close(zero[::2], forecast[::2])
            self.assertFalse(torch.equal(forecast[::2], forecast[1::2]))
            frames[1, 1, 0] = 0
            with self.assertRaisesRegex(ValueError, 'starting frame'):
                self.study.features(model, panel, 'ordinary')

    def test_omit_seed_from_both_axes_and_keep_matched_baselines(self):
        import numpy as np
        grid = np.zeros((3, 3, 4))
        grid[0, 2] = (6, 12, 18, 24)
        np.testing.assert_allclose(self.study.penalty(grid), [1, 2, 3, 4])
        data = np.zeros((2, 3, 3, 2, 2, 4))
        data[0, :, :, 1, 0] = grid
        data[0, :, :, 1, 1] = grid/2
        output = io.StringIO()
        self.study.effects(data, [1, 2, 3], csv.writer(output))
        rows = {tuple(r[:5]): list(map(float, r[5:])) for r in csv.reader(output.getvalue().splitlines())}
        self.assertEqual(len(rows), 2*2*3*4*2)
        self.assertEqual(rows['jepa', 'sharp', 'field', '', 'pooled'], [4, 1, 2, 1])
        self.assertEqual(rows['jepa', 'sharp', 'field_minus_raw', '', 'zero'], [2, .5, .5, 1])
        for skip in ('1', '3'):
            self.assertEqual(rows['jepa', 'sharp', 'field', skip, 'zero'], [0]*4)
        self.assertEqual(rows['jepa', 'sharp', 'field', '2', 'zero'], [12, 3, 3, 6])
        grid[0, 1] = np.nan
        for broken in (grid, grid[:2], grid[:1, :1]):
            with self.assertRaises(ValueError):
                self.study.penalty(broken)
