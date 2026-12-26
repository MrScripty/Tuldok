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
