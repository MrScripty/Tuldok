"""Ranked values, run lineage and optional prediction traces must refer to the same case."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_tuldok_project_builds as fixture
from tuldok_project import case_inspection as cases


class Trace(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.file = self.root / 'predictions.json'
        self.row = dict(case='a', step=2, target=1, prediction=4, error=3)

    def read(self, rows):
        self.file.write_text(json.dumps(rows))
        return cases._trace(self.file.read_bytes(), 'a', 'error', 3)

    def test_out_of_order_and_different_cases(self):
        rows, problem = self.read([self.row, dict(self.row, case='b'), dict(self.row, step=1, error=1)])
        self.assertIsNone(problem)
        self.assertEqual([r['step'] for r in rows], [1, 2])
        self.assertIn('disagrees', self.read([dict(self.row, error=2)])[1])
        self.assertIn('no saved prediction', self.read([])[1])

    def test_trace_is_optional_bounded_and_never_follows_links(self):
        outside = self.root / 'different.json'
        outside.write_text(json.dumps([self.row]))
        self.file.symlink_to(outside)
        with self.assertRaisesRegex(OSError, 'regular file'):
            cases.integrity.verified_files(self.root, '0' * 64, ['predictions.json'], limit=512, optional=True)
        self.assertEqual(cases._trace(None, 'a', 'error', 3)[0], [])
        self.file.unlink()
        for extra in ({}, {'step': None}, {'step': 0, 'prediction': float('nan')},
                      {'step': False}, {'step': 1, 'target': 'x' * 513}):
            with self.assertRaises(ValueError):
                self.read([self.row, dict(self.row, **extra)])
        with self.assertRaises(ValueError):
            self.read([dict(self.row, step=i) for i in range(cases.MAX_STEPS + 1)])


class ProducingRuns(fixture.BuildCase):
    def inspect(self):
        with self.opened() as project:
            return cases.inspect(project, 'score', 'fit-a', 'error')

    def test_unassessed_scratch_runs_do_not_offer_committed_provenance(self):
        self.assertTrue(self.build('benchmarks/score', scratch=True)['ok'])
        self.assertFalse(self.inspect()['rows'])

    def test_selection_and_trace_require_the_complete_group(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
values = [dict(case='case-2', metric='error', value=5, group=dict(region='upper')),
          dict(case='case-2', metric='error', value=4, group=dict(region='lower'))]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case='case-2', group='region=lower', target=1, prediction=5, error=4),
               dict(case='case-2', group='region=upper', target=1, prediction=6, error=5)], handle)
""" + source[source.index('document = '):])
        self.commit('Record predictions for repeated cases')
        self.build_all()
        with self.opened() as project:
            def inspect(**selection):
                return cases.inspect(project, 'score', 'fit-a', 'error', case='case-2', **selection)
            self.assertIsNone(inspect()['selected'])
            self.assertIsNone(inspect(case_group='region=missing')['selected'])
            for group, expected in [('region=upper', 6), ('region=lower', 5)]:
                for scope in ('', group):
                    row = inspect(case_group=group, group=scope)
                    self.assertEqual((row['selected'], row['selected_group']), ('case-2', group))
                    self.assertEqual(row['trace'][0]['prediction'], expected)
                    self.assertEqual(row['total'], 1 if scope else 2)
                direct = inspect(case_group=group, run=row['lineage'][0]['run'])
                self.assertEqual(direct['trace'], row['trace'])
                self.assertEqual(direct['total'], 1)

    def test_trace_uses_linked_runs_and_rejects_stale_input(self):
        self.assertFalse(self.inspect()['rows'])
        self.build_all()
        with patch.object(cases.run_lineage, 'MAX_RUNS', 2):
            bounded = self.inspect()
        self.assertTrue(bounded['truncated'])
        self.assertEqual(len(bounded['lineage']), 2)
        report = self.inspect()
        self.assertTrue(report['rows'], report)
        values = [r['value'] for r in report['rows'] if r['value'] is not None]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertIn('predictions.json', report['reason'])
        self.assertIn('datasets/numbers', [r['reference'] for r in report['lineage']])
        self.assertEqual(report['lineage'][0]['reference'], 'benchmarks/score')
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        weights.write_bytes(b'?' + weights.read_bytes()[1:])
        self.assertEqual(self.inspect()['lineage'], [])

    def test_baseline_pairs_full_groups_and_counts_the_union(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
regions = [('east', 2), ('west', 5), ('south', 7)] if arguments.name == 'zero' else [
    ('north', 2), ('east', 3), ('west', 1)]
values = [dict(case='same', metric='error', value=value, group=dict(region=region))
          for region, value in regions]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case='same', group='region=' + region, target=0, prediction=value, error=value)
               for region, value in reversed(regions)], handle)
""" + source[source.index('document = '):])
        self.commit('Use one repeated case in different groups')
        self.build_all()
        with self.opened() as project:
            def compare(**options):
                return cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero', **options)
            with patch.object(project, '_execute', wraps=project._execute) as queries:
                both = compare()
            self.assertFalse(any('FROM {schema}.runs WHERE id =' in call.args[0] for call in queries.call_args_list))
            self.assertEqual(both['comparison']['counts'], dict(lower=1, higher=1, equal=0, missing=2))
            self.assertEqual([r['baseline'] for r in both['rows']], [2, None, 5])
            self.assertEqual(compare(group='region=west')['comparison']['counts'],
                             dict(lower=1, higher=0, equal=0, missing=0))
            self.assertEqual(both['comparison']['lineage'][0]['reference'], 'benchmarks/score')
            self.assertEqual(both['trace'][0]['prediction'], 3)
            self.assertEqual(both['comparison']['trace'][0]['prediction'], 2)
            west = compare(group='region=west')
            self.assertEqual(west['comparison']['trace'][0]['prediction'], 5)
            missing = compare(group='region=north')
            self.assertFalse(missing['comparison']['trace'])
            self.assertIn('No matching row', missing['comparison']['trace_reason'])
            self.assertEqual(missing['trace'][0]['prediction'], 2)
            with self.assertRaises(cases.ProjectError):
                cases.inspect(project, 'score', 'fit-a', 'error', baseline='fit-a')

    def test_baseline_ambiguity_outside_the_filter_does_not_hide_the_subject(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
regions = ['east', 'west'] if arguments.name == 'zero' else ['east']
values = [dict(case='same', metric='error', value=1, group=dict(region=region)) for region in regions]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case='same', target=0, prediction=1, error=1)], handle)
""" + source[source.index('document = '):])
        self.commit('Leave the group out of an ambiguous baseline trace')
        self.build_all()
        with self.opened() as project:
            data = cases.inspect(project, 'score', 'fit-a', 'error', baseline='zero', group='region=east')
            self.assertEqual(data['trace'][0]['prediction'], 1)
            self.assertEqual(data['comparison']['counts']['equal'], 1)
            self.assertFalse(data['comparison']['trace'])
            self.assertIn('Ambiguous', data['comparison']['trace_reason'])

    def test_comparison_refuses_damaged_baseline_but_keeps_current_rows(self):
        self.build_all()
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        weights.write_bytes(b'?' + weights.read_bytes()[1:])
        with self.opened() as project:
            data = cases.inspect(project, 'score', 'zero', 'error', baseline='fit-a')
            self.assertTrue(data['rows'])
            self.assertIn('Rebuild', data['comparison']['reason'])
            self.assertNotIn('baseline', data['rows'][0])
