"""Check the random control by enumerating actual choices at fixed skip count."""
from importlib import metadata, util
from itertools import combinations, product
import sys
from unittest.mock import patch
from pathlib import Path
import unittest


def load(name):
    path = Path(__file__).resolve().parents[1]/'examples/model-families/lottery'/(name+'.py')
    spec = util.spec_from_file_location('lottery_'+name, path)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Lottery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Use a CPU-only PyTorch interpreter.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Use the model family CPU environment.') from exc
        cls.verify = load('verify')
        root = Path(__file__).resolve().parents[1]/'examples/model-families'
        paths = [str(root/name) for name in ('coasting', 'code', 'timing', 'feedback')]
        with patch.dict(sys.modules), patch.object(sys, 'path', paths+sys.path):
            cls.policy = load('lottery_eval')

    def test_equal_probability_for_eligible_starts_with_different_numbers_of_commands(self):
        import numpy as np
        actions = np.array([[1, 0, 0], [1, 1, 0], [1, 1, -1], [0, 0, 0]])
        gains = np.array([[2, 99, 99], [-3, 1, 99], [6, 3, 0], [99]*3], dtype=float)
        first = np.array([0, 3, 2, 3])
        # Every subset has equal weight regardless of its number of timing options.
        averages = []
        for subset in combinations(range(3), 2):
            alternatives = []
            for times in product(*(np.flatnonzero(actions[i]) for i in subset)):
                value = np.zeros(4)
                for row, t in zip(subset, times, strict=True):
                    value[row] = gains[row, t]
                alternatives.append(value)
            averages.append(np.mean(alternatives, axis=0))
        for result in (self.policy.expected_savings(actions, first, gains),
                       self.verify.expected(actions, first, gains)[0]):
            np.testing.assert_allclose(result['lottery'], np.mean(averages, axis=0))
            np.testing.assert_array_equal(result['selected'], [2, 0, 3, 0])
            np.testing.assert_array_equal(result['learned'], [2, 0, 0, 0])

    def test_no_skips_no_thrust_and_ineligible_step(self):
        import numpy as np
        for actions in (np.zeros((2, 3)), np.ones((2, 3))):
            scores = self.policy.expected_savings(actions, np.array([3, 3]), np.ones_like(actions))
            for value in scores.values():
                np.testing.assert_array_equal(value, [0, 0])
        for invalid in (0, -1, 4):
            with self.assertRaisesRegex(ValueError, 'nonzero'):
                self.policy.expected_savings(np.zeros((2, 3)), np.array([invalid, 3]), np.ones((2, 3)))

    def test_positive_mean_can_depend_on_one_fit_or_a_minority(self):
        for values, passed in [([5., 1., -2.], False), ([5., 5., -1., -1., -1.], False),
                               ([0., 0., 0.], False), ([2., 2., 0., -1.], True)]:
            self.assertEqual(self.verify.passes(self.verify.describe(values)), passed)

    def test_signed_effects_distinguish_timing_from_choice_of_start(self):
        rows = [dict(constant=dict(lottery=0., selected=0., learned=0., chosen=0, eligible=2),
                     clock=dict(lottery=-2., selected=-4., learned=1., chosen=1, eligible=2))]*2
        result = self.verify.summarize(rows)
        self.assertEqual(result['clock']['starts']['mean'], -2.)
        self.assertEqual(result['clock']['timing']['mean'], 5.)
        self.assertEqual(result['difference']['mean'], 3.)
        self.assertEqual(result['clock']['levels']['lottery'], -2.)
