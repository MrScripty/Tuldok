"""Known priority effects and controls on the cost-blind assignment."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest


def load(name):
    path = Path(__file__).parents[1]/'examples/model-families/demand'/(name+'.py')
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SteeringDemand(unittest.TestCase):
    def test_only_request_counts_determine_assignment(self):
        choose = load('assign').choose
        counts = {k: 1 for k in range(424, 400, -1)}
        counts[424] = 2
        self.assertEqual(choose(counts), [424, *range(401, 408)])
        for value in (-1, 2049, True, 1.5):
            with self.assertRaises(ValueError):
                choose({**counts, 406: value})
        del counts[424]
        with self.assertRaises(ValueError):
            choose(counts)

    def test_large_priority_gain_can_coexist_with_higher_cost(self):
        stats = load('demand_stats')
        # The selected controller improves by 4 but still costs 2 more than near.
        rows = {1: [dict(order_near=1, close_near=1, order_reverse=7, close_reverse=3)],
                2: [dict(order_near=1, close_near=1, order_reverse=1, close_reverse=1)]}
        result = stats.compare(rows, [1], rank=True)
        self.assertEqual((result['better'], result['ties']), (0, 1))
        self.assertEqual(result['gain'], 2e6/512)
        self.assertEqual(result['excess'], 1e6/512)
        self.assertEqual(result['vs_near'], -1e6/512)
        self.assertEqual(result['vs_reverse'], 0)

    def test_omission_does_not_refill_vacancies_and_ties_share_rank(self):
        compare = load('demand_stats').compare
        rows = {k: [dict(order_near=1, close_near=1, order_reverse=gain, close_reverse=0)]
                for k, gain in enumerate((2, 2, 3))}
        result = compare(rows, [0, 9], rank=True)
        self.assertEqual((result['better'], result['ties']), (1, 2))
        self.assertAlmostEqual(result['uniform'], 7/9*1e6/512)
        self.assertEqual(compare(rows, [9])['excess'], 0)
