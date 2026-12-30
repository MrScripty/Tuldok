"""W62 tests using independent switching orders and known response surfaces."""
import importlib.util
from itertools import permutations
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipUnless(np is not None, 'Requires NumPy.')
class TrainingEffects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parents[1]/'examples/plume-jepa/training_effects.py'
        spec = importlib.util.spec_from_file_location('training_effects', path)
        cls.study = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.study)

    def test_fit_switch_is_split_adjacent_in_each_original_order(self):
        cube = np.random.default_rng(720).normal(size=(2, 2, 2, 2))
        effects = [[], []]
        for order in permutations(('fit', 2, 3)):
            for pair in [(0, 1), (1, 0)]:
                index = [0]*4
                for part in order:
                    for axis in pair if part == 'fit' else [part]:
                        before = cube[tuple(index)]
                        index[axis] = 1
                        if axis < 2:
                            effects[axis].append(cube[tuple(index)]-before)
        result = list(self.study.split(cube))
        for row, values in zip(result, effects, strict=True):
            self.assertAlmostEqual(row['contribution'], np.mean(values))
            self.assertEqual(row['smallest'], min(values))
            self.assertEqual(row['largest'], max(values))
            self.assertAlmostEqual(row['fits'], sum(np.mean(v) for v in effects))

    def test_majority_alone_does_not_establish_dominance(self):
        seeds, scenes, calibration, test = np.indices((2,)*4).astype(float)
        cube = seeds+4*scenes
        self.assertTrue(list(self.study.split(cube))[1]['dominant'])
        cube -= 5*scenes*calibration*test
        row = list(self.study.split(cube))[1]
        self.assertGreater(row['contribution'], row['fits']/2)
        self.assertFalse(row['dominant'])
        cube[1, 1, 0, 1] = np.nan
        with self.assertRaises(ValueError):
            list(self.study.split(cube))

    def test_second_group_trained_on_first_scenes_uses_swapped_scores(self):
        def group(value):
            return dict(arms=self.study.ARMS, metrics=self.study.METRICS, twelve_seeds=np.arange(12),
                        twelve=np.full((12, 4, 2, 2, 2, 4, 64, 2), value))

        old, new = group(1.), group(2.)
        means = self.study.paired(old, new, 'twelve')
        np.testing.assert_array_equal(means[:, 0], 200)
        np.testing.assert_array_equal(means[:, 1], 100)
        new['twelve_seeds'] = np.arange(11, -1, -1)
        with self.assertRaises(ValueError):
            self.study.paired(old, new, 'twelve')
