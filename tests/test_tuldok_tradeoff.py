"""A second metric measures the same instances of the same fitted models."""
import unittest

from test_tuldok_project_uncertainty import _pair, _study
from tuldok_project import uncertainty, v1
from tuldok_project.errors import ProjectError


class Tradeoff(unittest.TestCase):
    def setUp(self):
        self.study = _study([_pair(i, [x, x]) for i, x in enumerate([-1, -2, 2, 3, 0])])
        self.study.secondary = _study([_pair(i, [y, y]) for i, y in enumerate([1, -2, 3, -4, 1])])
        self.study.benchmark['metric'] = dict(id='cost', better='lower')
        self.study.secondary.benchmark['metric'] = dict(id='quality', better='higher')

    def compare(self, limit=20):
        return uncertainty.tradeoff(self.study, fields=[], limit=limit, interval_method='paired-t')

    def test_all_directions_including_hidden_seeds_and_ties(self):
        report = self.compare(1)
        check = report['tradeoff']
        self.assertEqual(report['units'], 5)
        self.assertTrue(report['truncated'])
        self.assertEqual(len(report['examples']), 1)
        self.assertEqual(check['rows'], [dict(seed=0, primary=-1, other=1, outcome='better_better')])
        self.assertEqual(check['counts'], dict(better_better=1, better_worse=1, worse_better=1,
                                               worse_worse=1, tied_better=1))
        self.assertEqual(check['interval']['degrees_of_freedom'], 4)
        self.assertAlmostEqual(check['estimate']['difference'], -0.2)

    def test_replicates_average_within_case_before_direction(self):
        left, right = self.study.secondary.pairs[0]
        left.rows['c0', (('repeat', '2'),)] = (0, None)
        right.rows['c0', (('repeat', '2'),)] = (-2.5, None)
        with self.assertRaisesRegex(ProjectError, 'same'):
            self.compare()
        for study in (self.study, self.study.secondary):
            for pair in study.pairs:
                for panel in pair:
                    panel.rows.setdefault(('c0', (('repeat', '2'),)), panel.rows['c0', ()])
        row = self.compare()['tradeoff']['rows'][0]
        self.assertEqual(row['other'], .125)
        self.assertEqual(row['outcome'], 'better_better')

    def test_bad_evidence(self):
        other = self.study.secondary.pairs[0][1]
        other.rows['c0', ()] = (None, 'failed')
        with self.assertRaisesRegex(ProjectError, 'null'):
            self.compare()
        other.rows['c0', ()] = (0, None)
        self.study.pairs[1][0].evidence['training_runs'].append('a0')
        self.study.secondary.pairs[1][0].evidence['training_runs'].append('a0')
        with self.assertRaisesRegex(ProjectError, 'shared|Shared'):
            self.compare()

    def test_no_direction(self):
        del self.study.secondary.benchmark['metric']['better']
        with self.assertRaisesRegex(ProjectError, 'direction'):
            self.compare()

    def test_no_implicit_matrix_or_condition_selection(self):
        for extra in [dict(unit='case'), dict(unit='fit', secondary_metric='time'),
                      dict(unit='fit', change=['x', 'a', 'b']), dict(unit='fit', matrix_design={})]:
            with self.assertRaisesRegex(ProjectError, 'tradeoff'):
                v1.uncertainty('unused', 'cost', tradeoff='quality', **extra)
