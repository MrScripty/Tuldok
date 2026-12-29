"""Two condition measurements belong to the same case and training run."""
import math
import unittest

from tuldok_project import study_runs, uncertainty
from tuldok_project.errors import ProjectError


def paired(seed, effect):
    def panel(name, delta):
        fit = dict(run=name + str(seed), seed=seed, design_sha256=name, continued=False)
        evidence = dict(fit=fit, training_runs=[fit['run']])
        rows = {}
        for case, count in [('a', 1), ('b', 2), ('c', 1)]:
            for index in range(count):
                for condition, value in [('plain', 15), ('shift', 15 + delta + index)]:
                    groups = (('domain', condition), ('reading', str(index)), ('source', 'x' if case != 'c' else 'y'))
                    rows[case, groups] = (value, None)
        return study_runs.Panel(evidence, rows)

    return panel('left', 2), panel('right', 2 + effect)


CHANGE = ('domain', 'plain', 'shift')


def study():
    return study_runs.Study(dict(cases=dict(count=3)), [paired(i, x) for i, x in enumerate([2, 4, 6])])


class ConditionChange(unittest.TestCase):
    def test_omit_each_pair_keeps_condition_and_change_separate(self):
        data = study()
        for left, right in data.pairs:
            for key in right.rows:
                if dict(key[1])['domain'] == 'plain' and key[0] == 'c':
                    right.rows[key] = (21, None)
        report = uncertainty.analyse(data, unit='fit-source', change=CHANGE, group_by=['source'],
                                     limit=1, omit_one_fit=True)
        sensitivity = report['fit_sensitivity']
        self.assertEqual(set(sensitivity), {'before', 'after', 'change'})
        for name, expected in [('before', [3, 3, 3]), ('after', [5, 4, 3]), ('change', [2, 1, 0])]:
            self.assertEqual([row['remaining_mean'] for row in sensitivity[name]['omissions']], expected)

    def test_compare_changes_with_fit_interval_and_reverse_order(self):
        original = study()
        result = uncertainty.analyse(original, unit='fit', change=CHANGE, interval_method='paired-t')
        self.assertEqual(result['condition_change'], dict(field='domain', before='plain', after='shift'))
        self.assertEqual(result['contrast'], 'candidate_change_minus_baseline_change')
        self.assertEqual(result['status'], 'estimated')
        self.assertEqual(result['units'], 3)
        self.assertEqual(result['pairs'][0]['paired'], 4)
        self.assertEqual([e['difference'] for e in result['examples']], [2, 4, 6])
        self.assertAlmostEqual(result['estimate']['baseline'], 2 + 1/6)
        self.assertAlmostEqual(result['estimate']['candidate'], 6 + 1/6)
        levels = result['condition_estimates']
        self.assertEqual(levels['before'], dict(baseline=15, candidate=15, difference=0))
        self.assertAlmostEqual(levels['after']['baseline'], 17 + 1/6)
        self.assertAlmostEqual(levels['after']['candidate'], 21 + 1/6)
        self.assertEqual(levels['after']['difference'], 4)
        self.assertAlmostEqual(result['interval']['low'], 4 - 4.30265273*2/math.sqrt(3))
        reverse = uncertainty.analyse(original, unit='fit', change=['domain', 'shift', 'plain'],
                                      interval_method='paired-t')
        self.assertAlmostEqual(reverse['interval']['high'], -result['interval']['low'])
        self.assertEqual(reverse['condition_estimates'], dict(before=levels['after'], after=levels['before']))
        unchanged = uncertainty.analyse(original, unit='fit')
        self.assertEqual(unchanged['estimate']['difference'], 2)
        self.assertNotIn('condition_change', unchanged)
        self.assertNotIn('condition_estimates', unchanged)

    def test_preserve_nested_groups_and_shared_training_gate(self):
        data = study()
        result = uncertainty.analyse(data, unit='fit-source', group_by=['source'], change=CHANGE)
        self.assertEqual(result['axes']['panel_units'], 2)
        self.assertEqual(result['estimate']['baseline'], 2.125)
        self.assertEqual(result['condition_estimates']['after']['baseline'], 17.125)
        data.pairs[0][0].evidence['training_runs'].append('left1')
        self.assertIsNone(uncertainty.analyse(data, unit='fit', change=CHANGE)['interval'])

    def test_missing_in_both_arms_null_and_unmatched_other_labels_withhold_estimate(self):
        for defect in ('absent', 'null', 'unmatched'):
            data = study()
            for panel in data.pairs[0]:
                key = next(iter(panel.rows))
                value = panel.rows.pop(key)
                if defect == 'null':
                    panel.rows[key] = None, 'sensor failed'
                elif defect == 'unmatched':
                    panel.rows[key[0], key[1]+(('trial', 'other'),)] = value
            result = uncertainty.analyse(data, unit='fit', change=CHANGE, limit=1)
            self.assertEqual(result['status'], 'incomplete')
            self.assertIsNone(result['estimate'])
            self.assertIsNone(result['condition_estimates'])
            self.assertIsNone(result['interval'])
            first = result['pairs'][0]['missing_examples'][0]
            self.assertIn('plain', first['baseline'])
            if defect == 'null':
                self.assertIn('sensor failed', first['candidate'])

    def test_no_filtering_or_grouping_by_the_condition(self):
        for spec in ('abc', [], ('domain', 'plain', 'plain'), ('domain', False, 'shift'),
                     ('domain', '', 'shift'), ('domain', 'other', 'shift'), ('missing', 'a', 'b'),
                     ([], 'a', 'b'), ('domain', 'plain', 'shift', 'third')):
            with self.subTest(spec=spec), self.assertRaises(ProjectError):
                uncertainty.analyse(study(), unit='fit', change=spec)
        with self.assertRaises(ProjectError):
            uncertainty.analyse(study(), unit='fit', change=CHANGE, group_by=['domain'])
