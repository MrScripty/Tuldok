"""Known contrasts for the matched forecast assignment study."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest

spec = spec_from_file_location('cross_priority', Path(__file__).parents[1]/'examples/model-families/cross/cross_priority.py')
cross = module_from_spec(spec)
spec.loader.exec_module(cross)


class SteeringCross(unittest.TestCase):
    def test_rule_and_group_have_different_signs(self):
        # Switching to reverse saves 4 in one group and 6 in the other.
        self.assertEqual(cross.effects(5., 1., 8., 2.),
                         dict(rule=5., group=-2., interaction=-2., gap=3.))

    def test_replacements_and_values_have_opposing_effects(self):
        # Four replacements at 3 each compared with two at 5 each.
        self.assertEqual(cross.mechanism(12., 4, 10., 2), dict(frequency=8., value=-6.))
        self.assertIsNone(cross.mechanism(0., 0, 10., 2))

    def test_dominance_requires_robust_sign_and_magnitude(self):
        large = cross.effects(8., 1., 9., 2.)
        self.assertEqual(cross.dominant([large]), 'rule')
        self.assertIsNone(cross.dominant([large, cross.effects(2., 2., 1., 1.)]))
        self.assertIsNone(cross.dominant([cross.effects(3., 2., 2., 1.)]))
        self.assertIsNone(cross.dominant([cross.effects(1., 2., 3., 4.)]))

    def test_assignment_enumerates_exact_ties(self):
        result = cross.assignments([0., 1., 2., 3.], [3., 2., 3., 2.], [True, False, True, False])
        self.assertEqual((result['below'], result['equal'], result['above']), (4, 2, 0))
        self.assertEqual(result['assigned'], 2.5)
        self.assertEqual(result['mean'], 2.)

    def test_missing_or_nonfinite_input(self):
        for other in ([1.], [1., float('nan')]):
            with self.assertRaises(ValueError):
                cross.assignments([1., 2.], other, [True, False])
