"""Small independent checks for the steering intervention analysis."""
import importlib.util
from itertools import product
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'Requires NumPy')
class SteeringHorizons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1]/'examples/model-families/horizons/verify.py'
        spec = importlib.util.spec_from_file_location('horizon_checks', path)
        cls.verify = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.verify)

    def test_costs_preserve_first_action_and_horizon_order(self):
        states = np.zeros((32, 2))
        states[0] = (.12, -.05)
        costs = self.verify.exhaustive(states)
        np.testing.assert_array_equal(costs[:, 1, 1], 0.)
        for row, n in enumerate((1, 4, 7, 10)):
            best = [float('inf')]*3
            for moves in product([-1, 0, 1], repeat=n):
                x, v, cost = .12, -.05, 0.
                for action in moves:
                    v = .9*v + .045*action
                    x += v
                    cost += x*x + .4*v*v + .002*action*action
                index = moves[0]+1
                best[index] = min(best[index], cost)
            np.testing.assert_allclose(costs[row, 0], best, rtol=0, atol=1e-12)

    def test_ties_are_neither_wins_nor_switches(self):
        rows = {'grid-clock-a': dict(late=1., reverse=1., frozen=2.),
                'grid-constant-a': dict(late=1.)}
        history = [(np.array([[1], [-1]]), np.array([[.002], [-.001]]))]
        report = self.verify.summarize(rows, history, np.zeros((2, 1), dtype=bool))
        self.assertIsNone(report['disjoint']['benefit'])
        self.assertEqual(report['shared']['correct_better'], 1)
        self.assertEqual(report['shared']['reverse_better'], 1)
        self.assertEqual(report['shared']['changed'], 2)
        self.assertEqual(report['changed_winner'], 0)
        self.assertEqual(report['correct_wins'], 0)
        self.assertEqual(report['order_wins'], 0)

    def test_incomplete_state_panel_refused_before_comparison(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            value = dict(case='start-0', metric='late', value=1.)
            (path/'results.json').write_text(json.dumps(dict(subject='a', values=[value]*512)))
            with self.assertRaisesRegex(ValueError, 'panel'):
                self.verify.scores(path, 'a', ['late'])

    def test_replay_agrees_with_enumeration_at_one_decision(self):
        states = np.array([[.3, .02], [-.01, .027]], dtype='float32')
        costs = self.verify.exhaustive(states)[0]
        for action in (-1, 0, 1):
            chosen = np.full((2, 1), action)
            np.testing.assert_allclose(self.verify.replay(states, chosen), costs[:, action+1], atol=1e-7)
