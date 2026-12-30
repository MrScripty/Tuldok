"""Regression checks for the timing rule and observations in the steering study."""
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


@unittest.skipUnless(all(find_spec(p) for p in ('torch', 'numpy', 'safetensors')), 'Requires CPU study packages.')
class CommandTimeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import safetensors.torch  # noqa: F401
        import torch  # noqa: F401
        examples = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(examples/'plume-jepa'), str(examples/'plume-world/code')]
        with patch.object(sys, 'path', [*paths, *sys.path]), patch.dict(sys.modules):
            for name in ('timeline_effects', 'command_timeline', 'command_access', 'fit_readouts', 'simulate', 'jepa'):
                sys.modules.pop(name, None)
            import command_timeline
            import timeline_effects
            cls.study = command_timeline
            cls.analysis = timeline_effects

    def test_persistence_and_own_final_gap(self):
        crossing = self.analysis.crossing
        steps = [0, 8, 128, 256, 687]
        full = [0, 4, 5, 6, 10]
        self.assertEqual(crossing(steps, [full, [0, 1, 1, 1, 2]]), 128)
        self.assertEqual(crossing(steps, [full, [0, 9, 7, 8, 16]]), 256)
        self.assertEqual(crossing(steps, [full, [0, 9, 7, 2, 16]]), 687)
        for final in (0, -1):
            self.assertIsNone(crossing(steps, [full, [0, 0, 0, 0, final]]))
        for invalid in ([full[:-1]], [], [[0, 0, float('nan'), 1, 2]]):
            with self.assertRaises(ValueError):
                crossing(steps, invalid)
        with self.assertRaises(ValueError):
            crossing([0, 8, 8, 32, 64], [full])

    def test_deletion_removes_both_roles_and_recomputes_threshold(self):
        import numpy as np
        grid = np.zeros((2, 3, 3, 3, 2, 2, 4))
        grid[..., 2] = 10
        for i in range(3):
            grid[0, i, i, 1:, 1, 0, 2] += [4, 8]
        grid[0, 1, 2, 1, 1, 0, 2] += 6
        seeds, steps = (1, 2, 3), (0, 128, 687)
        rows, decisions = self.analysis.effects(grid, seeds, steps)
        gaps = {r['omit']: r['gap'] for r in rows if r['step'] == 128 and r['view'] == 'jepa'
                and r['width'] == 'sharp' and r['target'] == 'field'}
        self.assertEqual(gaps, {None: 3, 1: 1, 2: 4, 3: 4})
        primary, = [d for d in decisions if d['final'] > 0]
        self.assertEqual(primary['first'], 687)
        self.assertFalse(primary['early'])
        for bad in ((1, 2, 2), (1, 2)):
            with self.assertRaises(ValueError):
                self.analysis.effects(grid, bad, steps)
        grid[0, 1, 2, 0, 1, 0, 2] += 1
        with self.assertRaisesRegex(ValueError, 'initial'):
            self.analysis.effects(grid, seeds, steps)

    def test_incomplete_state_or_overlapping_families_fail_before_scoring(self):
        import numpy as np
        from tempfile import TemporaryDirectory
        from safetensors.torch import save_file
        import torch
        with TemporaryDirectory() as tmp, torch.random.fork_rng(devices=[]):
            root = Path(tmp)
            np.savez(root/'cal.npz', ids=[1])
            save_file({'8.target': torch.ones(1)}, root/'model.safetensors')
            for test, why in ((1, 'overlap'), (2, 'Incomplete')):
                np.savez(root/'test.npz', ids=[test])
                with self.assertRaisesRegex(ValueError, why):
                    self.study.evaluate(root/'test.npz', root/'cal.npz', root/'model.safetensors',
                                        'subject', 'test', root)
                self.assertFalse((root/'results.json').exists())
