import importlib.util
from itertools import product
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


def direct(x, v, commands):
    total = 0.
    for a in commands:
        v = .9*v + .045*a
        x += v
        total += x*x + .4*v*v + .002*a*a
    return total


@unittest.skipIf(np is None, 'Install the CPU model family environment.')
class Endings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1]/'examples/model-families/tail/endings.py'
        spec = importlib.util.spec_from_file_location('endings', source)
        cls.study = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.study)

    def test_independent_exhaustion_at_every_length(self):
        states = [(0., 0.), (.24, -.06), (.08, .025), (-.4, .16), (-.08, -.025)]
        for length in range(9):
            costs = self.study.minimum(np.array(states), length)
            reference = [min(direct(x, v, a) for a in product((-1, 0, 1), repeat=length)) for x, v in states]
            np.testing.assert_allclose(costs, reference, atol=1e-12, rtol=0)
            self.assertAlmostEqual(costs[2], costs[4])

    def test_last_command_and_no_offer(self):
        a = np.zeros((2, 10))
        a[0, 9] = 1
        boundary, best, actual = self.study.evaluate(np.zeros((2, 2)), a, np.array([9, 10]))
        np.testing.assert_array_equal(boundary, actual)
        np.testing.assert_array_equal(best, actual)
        self.assertAlmostEqual(actual[0], direct(0., 0., [1]))
        self.assertEqual(actual[1], 0)

    def test_future_recorded_actions_cannot_change_the_estimate(self):
        states = np.array([[.13, .01], [.13, .01]])
        actions = np.zeros((2, 10))
        actions[0, 2:] = 1
        prefix, best, actual = self.study.evaluate(states, actions, np.zeros(2, dtype=int))
        self.assertEqual(prefix[0], prefix[1])
        self.assertAlmostEqual(best[0], best[1])
        self.assertGreater(actual[0], actual[1])
        self.assertLess(best[0], actual[1])

    def test_invalid_horizon_and_commands(self):
        for length in (-1, 9):
            with self.assertRaises(ValueError):
                self.study.minimum(np.zeros((1, 2)), length)
        for action in (2, .01, float('nan')):
            with self.assertRaises(ValueError):
                self.study.evaluate(np.zeros((1, 2)), np.full((1, 10), action), np.zeros(1, dtype=int))

    def test_only_losses_contribute_to_optimal_reversal_counts(self):
        actual = np.array([-1., -.4, -.3, 1., 0.])
        best = np.array([.5, -.4, 1e-10, 1., 0.])
        row = self.study.contrast(np.stack((actual, best, actual)), actual)
        self.assertEqual(row['optimal_on_losses'], [1, 1, 1])
        self.assertEqual(row['lost'], 3)
        self.assertAlmostEqual(row['actual'], row['prefix']+row['remaining']+row['response'])

    def test_independent_exports_required(self):
        import sys
        from unittest.mock import patch

        spec = importlib.util.spec_from_file_location('report', Path(self.study.__file__).with_name('compare.py'))
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, endings=self.study):
            spec.loader.exec_module(module)
        first = dict(inventory='a', producers=list(range(128)), results={})
        for second in (first, dict(first, inventory='b'), dict(first, producers=list(range(127))),
                       dict(inventory='b', producers=list(range(128, 256)), results={'clock': []})):
            with self.assertRaises(ValueError):
                module.summary(first, second)
