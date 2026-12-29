"""A repeatedly losing reading can disappear in a family average."""
from copy import deepcopy
import unittest

from test_tuldok_project_uncertainty import _panel, _study
from tuldok_project import case_inspection
from tuldok_project.errors import ProjectError


class Recurrence(unittest.TestCase):
    def setUp(self):
        pairs = []
        for seed, deltas in [(3, [-10, 3, 1, 0, 2]), (17, [-2, 5, 7, 1, -1])]:
            keys = [('a', (('future', 'continue'),)), ('a', (('future', 'turn'),)),
                    ('b', ()), ('tie', ()), ('mixed', ())]
            left = _panel(f'a{seed}', {k: (10., None) for k in keys}, seed)
            right = _panel(f'b{seed}', {k: (10.+v, None) for k, v in zip(keys, deltas, strict=True)}, seed)
            pairs.append((left, right))
        self.study = _study(pairs, count=4)
        self.study.benchmark.update(reference='benchmarks/score', metric=dict(id='loss', better='lower'))

    def report(self, offset=0, limit=50):
        return case_inspection.recurring_report(self.study, offset=offset, limit=limit)

    def test_one_vote_per_seed_per_reading_and_hidden_case(self):
        page = self.report(limit=1)
        self.assertEqual((page['total'], page['hidden'], page['cases'], page['readings']), (2, 1, 4, 5))
        self.assertEqual([p['seed'] for p in page['pairs']], [3, 17])
        row, = page['rows']
        self.assertEqual((row['case'], row['group'], row['difference']), ('a', 'future=turn', 4))
        self.assertEqual((row['case_difference'], row['hidden']), (-1, True))
        self.assertEqual([p['difference'] for p in row['changes']], [3, 5])
        self.assertEqual(self.report(offset=1)['rows'][0]['case'], 'b')
        self.assertEqual(self.report(offset=2)['rows'], [])
        self.study.benchmark['metric']['better'] = 'higher'
        opposite, = self.report()['rows']
        self.assertEqual((opposite['group'], opposite['difference']), ('future=continue', -6))

    def test_reject_unavailable_or_inconsistent_evidence(self):
        key = ('tie', ())
        a, b = self.study.pairs[-1]
        b.rows[key] = (None, 'failed')
        with self.assertRaisesRegex(ProjectError, 'null'):
            self.report()
        for p in (a, b):
            del p.rows[key]
        with self.assertRaisesRegex(ProjectError, 'same'):
            self.report()
        for p in self.study.pairs[0]:
            del p.rows[key]
        with self.assertRaisesRegex(ProjectError, 'count'):
            self.report()

    def test_require_independent_designs_and_direction(self):
        self.study.pairs[0][0].evidence['training_runs'].append('b17')
        with self.assertRaisesRegex(ProjectError, 'shared|Shared'):
            self.report()
        self.study.pairs[0][0].evidence['training_runs'].pop()
        self.study.benchmark['metric']['better'] = 'none'
        with self.assertRaisesRegex(ProjectError, 'direction'):
            self.report()
        self.study.benchmark['metric']['better'] = 'lower'
        self.study.pairs.pop()
        with self.assertRaisesRegex(ProjectError, 'two'):
            self.report()

    def test_other_outcomes_use_exact_readings_even_outside_the_page(self):
        extra = deepcopy(self.study)
        extra.benchmark['metric'] = dict(id='quality', better='higher')
        self.study.components = (extra,)
        for (_, right), deltas in zip(extra.pairs, [(7, -1, 2, 0, 1), (7, -3, 5, 0, 1)], strict=True):
            for key, delta in zip(right.rows, deltas, strict=True):
                right.rows[key] = (10. + delta, None)
        page = self.report(limit=1)
        self.assertEqual(page['overlap']['quality'], dict(worse=1, better=1, tied=0, mixed=0))
        other = page['additional']['quality']
        self.assertEqual((other['total'], other['rows'][0]['group']), (1, 'future=turn'))
        reading = page['rows'][0]['also']['quality']
        self.assertEqual(reading['status'], 'worse')
        self.assertEqual([r['difference'] for r in reading['changes']], [-1, -3])
        second = self.report(offset=1, limit=1)
        self.assertEqual(second['overlap'], page['overlap'])
        self.assertEqual(second['additional']['quality']['rows'], [])
        self.assertEqual(second['rows'][0]['also']['quality']['status'], 'better')
        for i, (_, right) in enumerate(extra.pairs):
            right.rows[('a', (('future', 'turn'),))] = (10., None)
            right.rows[('b', ())] = (10. + i, None)
        self.assertEqual(self.report(offset=8)['overlap']['quality'], dict(worse=0, better=0, tied=1, mixed=1))

    def test_other_outcomes_reject_partial_or_unmatched_readings(self):
        extra = deepcopy(self.study)
        self.study.components = (extra,)
        extra.benchmark['metric'] = dict(id='quality', better='none')
        with self.assertRaisesRegex(ProjectError, 'direction'):
            self.report()
        extra.benchmark['metric']['better'] = 'higher'
        extra.pairs[0][0].rows[('tie', ())] = (None, 'unavailable')
        with self.assertRaisesRegex(ProjectError, 'null'):
            self.report()
        for pair in extra.pairs:
            for panel in pair:
                del panel.rows[('tie', ())]
                panel.rows[('tie', (('future', 'other'),))] = (1., None)
        with self.assertRaisesRegex(ProjectError, 'group'):
            self.report()
