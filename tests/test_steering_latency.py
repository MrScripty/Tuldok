"""Steering latency uses measured time with paired fits and independent evaluation exports."""
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT/'docs/plans/single-computer-ai-research'
ANALYSIS = runpy.run_path(str(ROOT/'examples/model-families/latency/compare.py'))


class Latency(unittest.TestCase):
    def setUp(self):
        self.primary = json.loads((PLAN/'f23-times.json').read_bytes())
        self.sessions = json.loads((PLAN/'f23-groups.json').read_bytes())

    def test_spending_and_both_decision_rules(self):
        result = ANALYSIS['compare'](*self.primary)
        self.assertAlmostEqual(result['fraction'], .49294, places=5)
        self.assertEqual(result['extra_shares'][0], 810/1024)
        self.assertAlmostEqual(result['extra_shares'][1], .2428, places=4)
        self.assertFalse(result['cheaper'])
        self.assertFalse(result['efficient'])
        for key, clock in result['clocks'].items():
            observations = self.primary[int(key.startswith('reverse'))]['records']
            totals = {k: sum(row[k][int(key.endswith('thread'))] for r in observations.values()
                             for panel in r['panels'] for row in panel['times']) for k in ('short', 'deep', 'close')}
            f = result['fraction']
            self.assertAlmostEqual(clock['close_over_mixture'],
                                   totals['close']/((1-f)*totals['short']+f*totals['deep']))
            self.assertGreater(clock['close_over_mixture'], 1)
            self.assertGreaterEqual(clock['contrasts']['close/deep']['faster'], 23)

    def test_skipping_small_groups(self):
        result = ANALYSIS['groups'](self.primary, self.sessions)
        self.assertEqual(result['work'], [5202, 2478120])
        self.assertEqual(result['comparisons']['close']['wins'], 20)
        self.assertAlmostEqual(result['retained'], .99406, places=5)

    def test_repeated_evaluations_or_different_models_refused(self):
        for key in ('run', 'fit'):
            row = self.primary[1]['records']['timing-clock-301']
            old = row[key]
            row[key] = self.primary[0]['records']['timing-clock-301']['run'] if key == 'run' else '0'*32
            with self.assertRaises(AssertionError):
                ANALYSIS['compare'](*self.primary)
            row[key] = old

    def test_order_and_outcome_checks(self):
        for key in ('times', 'digest'):
            panel = self.sessions[1]['records']['timing-clock-315']['panels'][2]
            old = panel[key]
            panel[key] = old[:-1]
            with self.assertRaises(AssertionError):
                ANALYSIS['groups'](self.primary, self.sessions)
            panel[key] = old
