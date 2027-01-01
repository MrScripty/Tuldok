"""Check truncated horizons, workload accounting and the fit omission criterion."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest

root = Path(__file__).parents[1]/'examples/model-families/gate'
spec = spec_from_file_location('gate_stats', root/'gate_stats.py')
stats = module_from_spec(spec)
spec.loader.exec_module(stats)


class Gate(unittest.TestCase):
    def test_forecast_at_seven_extends_once_and_eight_stops(self):
        self.assertEqual(stats.work([7, 7, 8, 9, 10], [True, False, False, False, False], 'full'),
                         [43, 5*40+6*4])
        with self.assertRaises(ValueError):
            stats.work([8], [True], 'full')

    def test_regrouping_changes_calls_but_preserves_work_per_vehicle(self):
        first = [0, 0]+[10]*510
        take = [True, True]+[False]*510
        self.assertEqual(stats.work(first, take, 'blocks'), [163, 40*512+36])
        self.assertEqual(stats.work(first, take, 'deal'), [166, 40*512+36])
        self.assertEqual(stats.work(first, take, 'full'), [43, 40*512+36])

    def test_require_both_omission_stability_and_a_row_budget(self):
        def fit(gain=50, rows=25, near=40):
            return dict(deep=dict(gain=100, rows=100), reverse=dict(gain=gain, rows=rows),
                        near=dict(gain=near, rows=25))

        passed = stats.decide([fit(), fit()])
        self.assertTrue(passed['budget_pass'])
        self.assertTrue(passed['more_efficient'])
        self.assertFalse(stats.decide([fit(49), fit(51)])['budget_pass'])
        self.assertFalse(stats.decide([fit(rows=26), fit()])['budget_pass'])
        self.assertFalse(stats.decide([fit(), fit(near=50)])['more_efficient'])
        self.assertFalse(stats.decide([fit(rows=0), fit()])['more_efficient'])
