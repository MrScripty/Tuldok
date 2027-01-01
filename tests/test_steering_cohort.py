"""Check grouping, the truncated horizon and the separate steering decisions."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest

root = Path(__file__).parents[1]/'examples/model-families/cohort'
spec = spec_from_file_location('cohort_stats', root/'cohort_stats.py')
stats = module_from_spec(spec)
spec.loader.exec_module(stats)


class Cohort(unittest.TestCase):
    def test_fewer_than_four_offers_prevents_extension_only_in_that_group(self):
        first = [10]*512
        first[0:4] = [1]*4
        first[128] = first[256] = 1
        blocks, rules = stats.layout(first, 'blocks')
        dealt, other = stats.layout(first, 'deal')
        self.assertEqual((blocks[0], dealt[0]), (4, 3))
        self.assertEqual(rules['group'][0][:4], [True]*4)
        self.assertFalse(any(other['group'][0]))
        self.assertEqual(rules['group'][1], [165, 40*512+6*(6+8)])
        self.assertEqual(other['group'][1], other['short'][1])
        self.assertEqual(other['deep'][1], [172, 40*512+6*18])

    def test_offer_at_seven_has_one_extra_command_and_eight_has_none(self):
        sizes, rules = stats.layout([7]*4+[8]*4+[9]*4+[10]*4, 'full')
        self.assertEqual(sizes, [4]*4+[0]*12)
        self.assertEqual(rules['group'], rules['deep'])
        self.assertEqual(rules['short'][1], [42, 40*16+6*8])
        self.assertEqual(rules['group'][1], [43, 40*16+6*12])

    def test_individual_and_aggregate_decisions_can_diverge(self):
        assess = stats.decide
        result = assess([100]*3, [95]*3, 1, 10, 1)
        self.assertTrue(result['aggregate_pass'])
        self.assertFalse(result['invariant'])
        self.assertFalse(assess([100]*3, [94, 94, 100], 1, 10, 0)['aggregate_pass'])
        self.assertFalse(assess([100]*3, [95]*3, 1, 11, 0)['aggregate_pass'])
        self.assertFalse(assess([0, 1], [0, 1], 1, 10, 0)['aggregate_pass'])
        self.assertFalse(assess([1, 1], [1, 1], 0, 0, 0)['aggregate_pass'])
