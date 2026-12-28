"""Exercise the search comparison without making Optuna an application dependency."""
import unittest

from scripts import benchmark_halving as search


class Comparison(unittest.TestCase):
    def test_decisions_use_only_available_scores_and_stop_at_rejection(self):
        first = {20: 1., 40: 2., 60: 3., 80: 4.}
        self.assertEqual(search.decisions(first, {}), [(20, True), (40, True), (80, True)])
        self.assertEqual(search.decisions(first, {20: 1., 40: 1., 80: 4.}), [(20, True), (40, False)])
        self.assertEqual(search.decisions(first, {20: 0.}), [(20, False)])

    def test_check_rejects_wrong_fit_reuse_and_late_or_false_decisions(self):
        first = dict(fit='a', state='completed', steps=240, decisions=[(20, True)])
        other = dict(fit='b', state='pruned', steps=26, decisions=[(20, False)])
        self.assertEqual(search.check_extension(first, [first, other], [(20, False)]), 6)
        for changed in [dict(first, fit='x'), dict(first, steps=239)]:
            with self.assertRaises(ValueError):
                search.check_extension(first, [changed, other], [(20, False)])
        for changed in [dict(other, fit='a'), dict(other, state='completed'),
                        dict(other, decisions=[(40, False)]), dict(other, steps=19)]:
            with self.assertRaises(ValueError):
                search.check_extension(first, [first, changed], [(20, False)])
