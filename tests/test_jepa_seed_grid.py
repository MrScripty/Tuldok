"""Check the seed intervention decision on constructed complete grids."""
import importlib.util
from importlib import metadata
from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1]/'examples/plume-jepa/seed_grid.py'
spec = importlib.util.spec_from_file_location('seed_grid', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def grid(init, stream, diagonal):
    seeds = range(len(init)+1)
    cells = dict.fromkeys(product(seeds, repeat=2), -3)
    for k, (i, s, d) in enumerate(zip(init, stream, diagonal, strict=True), 1):
        cells[k, 0] += i
        cells[0, k] += s
        cells[k, k] += d
    return cells


class SeedGrid(unittest.TestCase):
    def test_separate_switches_and_matched_means(self):
        cells = {(i, s): 3*i+s-2 for i, s in product(range(6), repeat=2)}
        result = module.contrasts(cells, 0)
        self.assertEqual(result['average'], dict(diagonal=12, initialization=9, stream=3, interaction=0))
        self.assertEqual(result['sufficient'], dict(initialization=True, stream=False))
        self.assertEqual(result['margins'][1], dict(seed=1, fixed_init=3.5, fixed_stream=6.5))

    def test_teacher_axis_measures_a_column_switch(self):
        cells = grid([1]*5, [4]*5, [5]*5)
        result = module.contrasts(cells, 0, axes=('student', 'teacher'))
        self.assertEqual(result['sufficient'], dict(student=False, teacher=True))
        self.assertEqual(result['average'], dict(student=1, teacher=4, diagonal=5, interaction=0))
        first = result['margins'][0]
        self.assertAlmostEqual(first['fixed_student'], -3+20/6)
        self.assertAlmostEqual(first['fixed_teacher'], -3+5/6)
        with self.assertRaises(ValueError):
            module.contrasts(cells, 0, axes=('teacher', 'teacher'))

    def test_both_switches_can_qualify_or_neither(self):
        for change, qualifies in [(0, False), (2, False), (3, True)]:
            result = module.contrasts(grid([change]*5, [change]*5, [4]*5), 0)
            self.assertEqual(result['sufficient'], dict(initialization=qualifies, stream=qualifies))
            self.assertEqual(result['average']['interaction'], 4-2*change)

    def test_large_mean_cannot_hide_an_omission_or_reversal(self):
        result = module.contrasts(grid([1, 1, 1, 1, 9], [5, 5, 5, 5, -1], [4]*5), 0)
        self.assertEqual(result['omissions']['5']['initialization'], 1)
        self.assertEqual(result['sufficient'], dict(initialization=False, stream=False))
        negative = module.contrasts(grid([5, 5], [5, 5], [-1, 2]), 0)
        self.assertFalse(any(negative['sufficient'].values()))

    def test_pilot_has_no_omission_or_decision(self):
        result = module.contrasts(grid([3], [1], [4]), 0)
        self.assertEqual(result['omissions'], {})
        self.assertIsNone(result['sufficient'])

    def test_invalid_grid(self):
        cells = grid([2], [1], [3])
        for invalid in ({}, {(0, 0): 1}, {**cells, (0, 2): 2}, {**cells, (0, 1): float('nan')}):
            with self.assertRaises(ValueError):
                module.contrasts(invalid, 0)
        with self.assertRaises(ValueError):
            module.contrasts(cells, 2)


class LocalTeacher(unittest.TestCase):
    def test_generated_control_matches_profile_and_rejects_changed_trainer(self):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                self.skipTest('Requires CPU PyTorch.')
            for name in ('numpy', 'safetensors'):
                metadata.version(name)
        except metadata.PackageNotFoundError:
            self.skipTest('Requires study dependencies.')
        # Load native modules before restoring the example import namespace.
        import torch  # noqa: F401
        import safetensors.torch  # noqa: F401
        with patch.object(sys, 'path', [str(path.parent), *sys.path]), patch.dict(sys.modules):
            for name in ('prepare', 'prepare_teacher', 'prepare_readouts', 'prepare_seed_grid', 'jepa', 'simulate'):
                sys.modules.pop(name, None)
            import prepare_seed_grid as study
            with TemporaryDirectory() as tmp:
                root = Path(tmp)/'source'
                study.prepare_teacher(root, 'six', True)
                self.assertEqual(study.generated_seeds(root, 'quick'), (307, 311))
                with self.assertRaisesRegex(ValueError, 'unmodified'):
                    study.generated_seeds(root, 'six')
                (root/'code/jepa.py').write_text('# changed')
                with self.assertRaisesRegex(ValueError, 'unmodified'):
                    study.generated_seeds(root, 'quick')
