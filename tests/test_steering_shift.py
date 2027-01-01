"""Equal-work and transport checks for the steering study."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest

spec = spec_from_file_location('shift_stats', Path(__file__).parents[1]/'examples/model-families/shift/shift_stats.py')
stats = module_from_spec(spec)
spec.loader.exec_module(stats)


class Shift(unittest.TestCase):
    def test_preserve_shared_and_take_exclusive_in_panel_order(self):
        near, reverse = stats.match([True, False, True, True, True], [False, True, True, False, False])
        self.assertEqual(near, [0, 2])
        self.assertEqual(reverse, [1, 2])
        self.assertEqual(stats.match([False, True], [True, True]), ([1], [1]))
        self.assertEqual(stats.match([], []), ([], []))
        with self.assertRaises(ValueError):
            stats.match([False], [False, True])

    def test_expectation_matches_all_subsets_including_zero_or_full(self):
        from itertools import combinations
        from statistics import mean
        for k in range(5):
            costs = [1., 2., -4., 7.]
            expected = mean(sum(v) for v in combinations(costs, k))
            self.assertAlmostEqual(stats.expected(costs, k), expected)
        self.assertEqual(stats.expected([], 0), 0.)
        with self.assertRaises(ValueError):
            stats.expected([], 1)

    def test_one_panel_or_fit_cannot_carry_the_result(self):
        rows = [[1.]*4 for _ in range(12)]+[[-1.]*4 for _ in range(12)]
        labels = ['reverse']*12+['near']*12
        self.assertTrue(stats.decide(rows, labels)['passed'])
        rows[0] = [0.]*4
        self.assertEqual(stats.decide(rows, labels)['full']['ties'], 1)
        narrow = [[1.]*4]+[[-1.]*4 for _ in range(23)]
        self.assertFalse(stats.decide(narrow, ['reverse']+['near']*23)['passed'])
        rows[:12] = [[-1., -1., -1., 5.]]*12
        self.assertFalse(stats.decide(rows, labels)['passed'])
        with self.assertRaises(ValueError):
            stats.decide(rows[:-1], labels)
