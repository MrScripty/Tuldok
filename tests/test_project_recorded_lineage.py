import json
import unittest
from unittest.mock import Mock, patch

from tuldok_project import run_lineage


class RecordedLineageTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(id='eval', reference='steps/test', subject='', commit='abc')
        self.links = {'eval': ('steps/test', {'candidate': 'fit', 'reference': 'data'}),
                      'fit': ('recipes/base', {'train': 'data'}), 'data': ('datasets/bank', {})}
        self.project = Mock()
        self.project._execute.side_effect = self.rows

    def rows(self, sql, args):
        for key in args[0]:
            ref, inputs = self.links[key]
            spec = {name: {'from': self.links[parent][0], 'output': 'artifact'}
                    for name, parent in inputs.items()}
            doc = dict(kind=ref.split('/')[0][:-1], run=dict(inputs=spec))
            edges = {name: dict(reference=self.links[parent][0], output='artifact', run_id=parent)
                     for name, parent in inputs.items()}
            yield key, ref, '', 'abc', json.dumps(doc), edges

    def test_shared_producers_are_loaded_in_batches_with_a_bound_per_root(self):
        self.links['second'] = ('steps/second', {'candidate': 'fit'})
        roots = [dict(run_id=k, reference=self.links[k][0], subject='', commit='abc')
                 for k in ('eval', 'second')]
        with patch.object(run_lineage, 'MAX_RUNS', 3):
            sources = run_lineage.recorded_sources(self.project, roots)
        self.assertEqual(list(sources), ['fit', 'data'])
        self.assertEqual(self.project._execute.call_count, 2)
        self.assertEqual(self.project._execute.call_args_list[1].args[1][0], ['data', 'fit'])

    def test_refuse_different_versions_of_one_input_in_the_same_inventory(self):
        from tuldok_project import builds
        from tuldok_project.errors import ProjectError

        self.links['second'] = ('steps/second', {'candidate': 'earlier'})
        self.links['earlier'] = ('recipes/base', {})
        roots = [dict(run_id=k, reference=self.links[k][0], subject='', commit='abc')
                 for k in ('eval', 'second')]
        products = [dict(run_id=k, reference=self.links[k][0], subject='', commit='abc')
                    for k in ('fit', 'data', 'earlier')]
        with patch.object(builds, '_products', return_value=products), self.assertRaisesRegex(
                ProjectError, 'Multiple runs of recipes/base'):
            builds._including_inputs(self.project, roots, True)

    def test_failed_check_never_blames_a_new_fit_or_an_unrelated_product(self):
        products = {(ref, subject): dict(run_id=run, reference=ref, subject=subject, definition=definition,
                                        inputs=inputs, current=True, commit=commit, state='succeeded', scratch=False)
                    for run, ref, subject, commit, definition, inputs in self.rows(None, (list(self.links),))}
        data = ('datasets/bank', '')
        fit = ('recipes/base', '')
        inspection = Mock(products=products, product_problems={data: 'its bytes changed'})

        def reason():
            return run_lineage.failed_check(inspection, 'eval', 'steps/test', '')

        self.assertEqual(reason(), ('datasets/bank', 'data', 'its bytes changed'))
        with patch.object(run_lineage, 'MAX_RUNS', 2):
            self.assertIsNone(reason())
        with patch.dict(products[fit], run_id='new'):
            self.assertIsNone(reason())
        with patch.dict(products[fit], current=False):
            self.assertIsNone(reason())
        with patch.dict(products[fit], inputs={'train': {}}):
            self.assertIsNone(reason())
        inspection.product_problems = {('recipes/other', ''): 'its bytes changed'}
        self.assertIsNone(reason())

    def test_export_does_not_follow_unselected_runs_or_guess_missing_metadata(self):
        from tuldok_project.errors import ProjectError
        producer = dict(run_id='eval', scratch=False, adopted=False, **self.row)
        found = run_lineage.export_inputs(self.project, [producer])
        self.assertEqual(list(found), ['eval'])
        self.assertEqual(found['eval']['reference']['run_id'], 'data')
        self.assertEqual(self.project._execute.call_count, 1)
        with self.assertRaises(ProjectError):
            run_lineage.export_inputs(self.project, [dict(producer, commit='def')])

    def test_shared_producer_keeps_both_roles_and_exact_id(self):
        found = run_lineage.recorded_lineage(self.project, self.row)
        self.assertEqual(found['state'], 'complete')
        rows = {record['run']: record for record in found['runs']}
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows['eval']['inputs']['reference']['run_id'], 'data')
        self.assertEqual(rows['fit']['inputs']['train']['run_id'], 'data')
        self.assertEqual(rows['data']['depth'], 1)

    def test_wrong_commit_or_cycle_cannot_look_complete(self):
        stale = dict(self.row, commit='def')
        self.assertEqual(run_lineage.recorded_lineage(self.project, stale)['state'], 'unavailable')
        self.links['data'][1]['loop'] = 'fit'
        self.assertEqual(run_lineage.recorded_lineage(self.project, self.row)['state'], 'unavailable')

    def test_limit_does_not_publish_partial_tree(self):
        with patch.object(run_lineage, 'MAX_RUNS', 2):
            result = run_lineage.recorded_lineage(self.project, self.row)
        self.assertEqual(result['state'], 'truncated')
        self.assertEqual(result['runs'], [])
