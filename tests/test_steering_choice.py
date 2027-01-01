"""Predeclared steering decisions and their controls, without PyTorch."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest


def load(name):
    path = Path(__file__).parents[1]/'examples/model-families/choice'/(name+'.py')
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Choice(unittest.TestCase):
    def test_calibration_uses_paired_cost_and_exact_panels(self):
        add = load('add')
        rows = [dict(metric=m, case=f'p{p}-{i}', value=1)
                for m in ('near_full', 'reverse_full') for p in range(720401, 720405) for i in range(512)]
        self.assertEqual(add.choose(rows[::-1]), 'near')
        rows[0]['value'] = 2
        self.assertEqual(add.choose(rows), 'reverse')
        for changed in (rows[1:], rows+[rows[0]], [dict(rows[0], case='p720501-0'), *rows[1:]],
                        [dict(rows[0], value=float('nan')), *rows[1:]]):
            with self.assertRaises(ValueError):
                add.choose(changed)

    def test_assignments_count_ties_and_keep_the_same_number_of_labels(self):
        stats = load('choice_stats')
        self.assertEqual(stats.rank([1., 2., 2., -3.], [True, True, False, False]),
                         dict(total=6, as_good=3))
        self.assertEqual(stats.rank([0., 0., 0.], [True, False, False]), dict(total=3, as_good=3))

    def test_selecting_all_winners_can_still_exceed_the_budget(self):
        stats = load('choice_stats')
        panel = dict(near=4, reverse=3, chosen=3, rows=25, extra=100)
        other = dict(panel, near=3, reverse=4)
        fits = [[row.copy() for _ in range(4)] for row in [panel, other]*12]
        self.assertTrue(stats.decide(fits)['adopt'])
        fits[0][0]['rows'] += 1
        self.assertFalse(stats.decide(fits)['adopt'])

    def test_advantage_from_one_fit_or_one_panel_fails(self):
        stats = load('choice_stats')
        near = dict(near=3, reverse=4, chosen=3, rows=1, extra=5)
        reverse = dict(near=4, reverse=3, chosen=3, rows=1, extra=5)
        fits = [[near]*4 for _ in range(23)] + [[reverse]*4]
        self.assertFalse(stats.decide(fits)['adopt'])
        fits = [[dict(near, chosen=4)]*3+[dict(reverse, near=8)] for _ in range(12)] + [[near]*4 for _ in range(12)]
        result = stats.decide(fits)
        self.assertEqual(result['full']['correct'], 24)
        self.assertLess(result['omit_panel'][3]['over_near'], 0)
        self.assertFalse(result['adopt'])

    def test_winning_the_average_does_not_override_poor_prediction(self):
        stats = load('choice_stats')
        near = dict(near=3, reverse=8, chosen=3, rows=1, extra=5)
        reverse = dict(near=8, reverse=3, chosen=3, rows=1, extra=5)
        wrong = dict(near=4, reverse=3, chosen=4, rows=1, extra=5)
        fits = [[r]*4 for r in [near]*9+[reverse]*8+[wrong]*7]
        result = stats.decide(fits)
        self.assertEqual(result['full']['correct'], 17)
        self.assertGreater(min(d['over_near'] for d in result['omit_fit']), 0)
        self.assertFalse(result['adopt'])
