"""Exhaustively check short horizons without the planner's recursion or bounds."""
import itertools
from pathlib import Path
import runpy
import unittest


planner = runpy.run_path(str(Path(__file__).resolve().parents[1]/'examples/model-families/steering/planner.py'))


def cost(x, v, actions):
    total = 0
    for a in actions:
        v = (90*v+4.5*a)/100
        x += v
        total += x*x + .4*v*v + .002*a*a
    return total


class Steering(unittest.TestCase):
    def test_all_short_action_sequences(self):
        for initial in [(0, 0), (.23, -.11), (-.72, -.175), (.91, .13), (.02, .045), (-.01, -.005)]:
            for n in range(1, 9):
                best = min(cost(*initial, seq) for seq in itertools.product([-1, 0, 1], repeat=n))
                value, seq = planner['optimal'](*initial, n)
                self.assertEqual(len(seq), n)
                self.assertLessEqual(set(seq), {-1, 0, 1})
                self.assertAlmostEqual(best, cost(*initial, seq), places=10)
                self.assertAlmostEqual(best, value, places=10)

    def test_full_horizon_reflection_and_bound(self):
        for x, v in [(1., .18), (.42, -.11), (-.25, .01)]:
            best, seq = planner['optimal'](x, v, 20)
            self.assertAlmostEqual(cost(x, v, seq), best, places=10)
            self.assertAlmostEqual(planner['optimal'](-x, -v, 20)[0], best, places=10)
            self.assertLessEqual(best, cost(x, v, planner['rounded'](x, v, 20))+1e-10)

    def test_unfinished_search_is_never_a_verdict(self):
        with self.assertRaises(RuntimeError):
            planner['optimal'](.5, .1, 20, limit=1)
