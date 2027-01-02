"""Matched steering controls. No training runtime required."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest


def load(name):
    path = Path(__file__).parents[1]/'examples/model-families/priority'/(name+'.py')
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rules = load('priority_rules')


class Schedule(unittest.TestCase):
    def test_common_requests_are_compulsory_including_ties(self):
        for key in rules.POLICIES:
            self.assertEqual(rules.schedule([0., .001, -.00075, .00075], key), [0, 2])
            self.assertEqual(rules.schedule([], key), [])
        self.assertEqual(rules.schedule([.00075, -.000751], 'order_near'), [0])

    def test_rank_only_the_eligible_requests_then_return_in_input_order(self):
        gaps = [-.002, .0004, -.003, -.001, .0003, -.0001, -.001]
        for gate in ('order_near', 'close_near', 'far_near'):
            self.assertEqual(rules.schedule(gaps, gate), [1, 4, 5])
        self.assertEqual(rules.schedule(gaps, 'order_reverse'), [0, 2, 5])
        self.assertEqual(rules.schedule(gaps, 'close_reverse'), [3, 5, 6])
        self.assertEqual(rules.schedule(gaps, 'far_reverse'), [0, 2, 5])
        gaps = [.0005, .0002, -.001, .0002, .0005, -.0006]
        self.assertEqual(rules.schedule(gaps, 'close_near'), [1, 5])
        self.assertEqual(rules.schedule(gaps, 'far_near'), [0, 5])

    def test_bad_priority_and_unknown_gaps(self):
        for gaps, key in [([0.], 'deep'), ([float('nan')], 'close_near'), ([float('inf')], 'far_reverse')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                rules.schedule(gaps, key)


class Decisions(unittest.TestCase):
    stats = load('priority_stats')

    def test_bound_allows_harmful_forced_predictions(self):
        import itertools
        from statistics import mean
        values = [-7., 0., -1., 4.]
        for k in range(5):
            possible = [sum(c) for c in itertools.combinations(values, k)]
            self.assertEqual(self.stats.bounds(values, k), (mean(possible), max(possible)))
        self.assertEqual(self.stats.bounds([], 0), (0., 0.))
        with self.assertRaises(ValueError):
            self.stats.bounds(values, 5)

    def test_population_cannot_hide_a_single_decisive_controller_or_panel(self):
        labels = ['reverse']*8+['near']*16
        gaps = [[1.]*4]*8 + [[-1.]*4]*16
        self.assertTrue(self.stats.verdict(gaps, labels)['passed'])
        gaps[:8] = [[4.]*4]+[[0.]*4]*7
        self.assertFalse(self.stats.verdict(gaps, labels)['over_near']['passed'])
        gaps[:8] = [[4., -1., -1., -1.]]*8
        self.assertEqual(self.stats.verdict(gaps, labels)['correct'], 24)
        self.assertFalse(self.stats.verdict(gaps, labels)['passed'])
        with self.assertRaises(ValueError):
            self.stats.margins(gaps[:-1])
