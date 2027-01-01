"""Check timing controls without loading a network or a study database."""
import importlib.util
import itertools
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest('Use the model family CPU environment.') from exc


path = Path(__file__).parents[1]/'examples/model-families/schedule/schedule_eval.py'
spec = importlib.util.spec_from_file_location('schedule_eval', path)
schedule = importlib.util.module_from_spec(spec)
spec.loader.exec_module(schedule)


class Timing(unittest.TestCase):
    def test_shuffle_is_the_expectation_over_whole_permutations_of_times(self):
        actions = np.array([[1, 0, -1], [-1, 0, -1], [1, 0, 1], [1, 1, 0], [1, 0, 1]])
        times = np.array([0, 2, 2, 1, 3])
        gains = np.array([[1, 999, 2], [5, 999, -2], [4, 999, -1], [3, 6, 999], [7, 999, 8]])
        rows = schedule.controls(actions, times, gains)
        draws = [[gains[i, t] for i, t in enumerate(order)] for order in itertools.permutations(times[:3])]
        np.testing.assert_allclose(rows['permuted'], [*np.mean(draws, axis=0), 6, 0])
        np.testing.assert_array_equal(rows['first'], [1, 5, 4, 3, 0])
        np.testing.assert_array_equal(rows['last'], [2, -2, -1, 6, 0])
        # The middle target chooses the earlier thrust on a tie. One target for the whole fit.
        np.testing.assert_array_equal(rows['best'], [1, 5, 4, 6, 0])

    def test_no_skips_and_a_tie_between_targets(self):
        gains = np.array([[1, 0], [0, 1]])
        rows = schedule.controls(np.zeros((2, 2)), np.array([2, 2]), gains)
        for row in rows.values():
            np.testing.assert_array_equal(row, [0, 0])
        rows = schedule.controls(np.ones((2, 2)), np.array([0, 1]), gains)
        np.testing.assert_array_equal(rows['best'], [1, 0])
        np.testing.assert_array_equal(rows['permuted'], [.5, .5])
