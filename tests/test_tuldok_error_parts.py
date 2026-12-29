"""A breakdown must account for every original measurement before averaging."""
import unittest

from test_tuldok_project_uncertainty import _pair, _study
from tuldok_project import uncertainty, v1
from tuldok_project.errors import ProjectError


class Breakdown(unittest.TestCase):
    def setUp(self):
        def study(name, effects, baseline):
            result = _study([_pair(i, [d, d]) for i, d in enumerate(effects)], count=2)
            result.benchmark['metric'] = dict(id=name)
            for pair in result.pairs:
                for panel in pair:
                    panel.rows['c1', ()] = (panel.rows['c1', ()][0]-1+baseline, None)
                    panel.rows['c0', (('repeat', '2'),)] = (0., None)
            return result
        self.study = study('error', [3, -1, 2], 3)
        self.study.components = [study('a', [5, 2, 1], 1), study('b', [-2, -3, 1], 2)]

    def report(self):
        return uncertainty.breakdown(self.study, unit='fit', group_by=[], interval_method='paired-t', limit=1)

    def test_same_unit_weight_and_examples_with_signed_cancellation(self):
        report = self.report()
        self.assertEqual(report['units'], 3)
        self.assertEqual(report['estimate']['difference'], 1)
        a, b = report['components']
        self.assertEqual(a['estimate']['difference'], 2)
        self.assertEqual(b['estimate']['difference'], -1)
        self.assertEqual(b['interval']['degrees_of_freedom'], 2)
        self.assertEqual(len(a['examples']), 1)
        self.assertEqual(a['examples'][0]['baseline_seed'], 0)
        self.assertEqual(a['examples'][0]['difference'], 3.75)

    def test_opposite_mistakes_do_not_cancel(self):
        rows = self.study.components[0].pairs[-1][1].rows
        rows['c0', ()], rows['c0', (('repeat', '2'),)] = (3, None), (-2, None)
        with self.assertRaisesRegex(ProjectError, 'c0'):
            self.report()

    def test_missing_null_mismatched_units_and_overflow(self):
        part = self.study.components[0]
        rows = part.pairs[1][1].rows
        for value in (None, 1e308, float('nan')):
            rows['c0', ()] = (value, None)
            with self.assertRaises(ProjectError):
                self.report()
        rows['c0', ()] = (2., None)
        part.benchmark['metric']['units'] = 'ms'
        with self.assertRaisesRegex(ProjectError, 'units'):
            self.report()
        del part.benchmark['metric']['units']
        del rows['c0', ()]
        with self.assertRaisesRegex(ProjectError, 'same'):
            self.report()

    def test_selection_validation(self):
        for parts in ([], 'xy', ['x'], ['x', 'x'], ['x', 'error'], ['x', 1], list('abcdefghi')):
            with self.assertRaisesRegex(ProjectError, 'component'):
                v1.uncertainty('unused', 'error', [], unit='fit', components=parts)
        for other in (dict(tradeoff='cost'), dict(matrix_design={}), dict(secondary_metric='cost')):
            with self.assertRaisesRegex(ProjectError, 'component'):
                v1.uncertainty('unused', 'error', [], unit='fit', components=['x', 'y'], **other)

    def test_tiny_relative_discrepancy_can_swallow_the_whole_effect(self):
        for side in (0, 1):
            self.study.pairs[0][side].rows['c0', ()] = (1e13+side, None)
            self.study.components[0].pairs[0][side].rows['c0', ()] = (1e13, None)
            self.study.components[1].pairs[0][side].rows['c0', ()] = (0., None)
        with self.assertRaisesRegex(ProjectError, 'paired difference'):
            self.report()

    def test_changes_keep_the_same_groups_and_component_signs(self):
        for study in [self.study, *self.study.components]:
            for pair in study.pairs:
                for panel in pair:
                    panel.rows = {(case, labels+(('width', name),)): (multiplier*value, None)
                                  for (case, labels), (value, _) in panel.rows.items()
                                  for name, multiplier in [('narrow', 2), ('wide', 1)]}
        result = uncertainty.breakdown(self.study, unit='fit', interval_method='paired-t',
                                       change=('width', 'narrow', 'wide'))
        self.assertEqual(result['estimate']['difference'], -1)
        self.assertEqual([p['estimate']['difference'] for p in result['components']], [-2, 1])
