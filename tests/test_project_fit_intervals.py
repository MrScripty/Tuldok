"""Delegated comparisons of current benchmark products with the installed SDK."""
import json
import unittest
from unittest.mock import patch

import agent_api
from test_tuldok_project_http import Served
from test_tuldok_seed_pairs import SeedFixture
from tuldok_project import schema_match, v1
from tuldok_project.errors import ProjectError

NAME = 'project.intervals'
ARGS = dict(benchmark='score', metric='error', baseline_prefix='base-', candidate_prefix='try-', unit='fit')


class Arguments(unittest.TestCase):
    def test_unit_and_selection_are_explicit_and_cannot_be_downgraded(self):
        schema = agent_api.contract(NAME, 2)['input_schema']
        validator = schema_match.validator(schema)
        for args in (dict(benchmark='score'), dict(benchmark='score', unit='case-row'), ARGS,
                     dict(ARGS, unit='within-fit', interval_method='paired-t'),
                     dict(ARGS, unit='fit-case'), dict(ARGS, unit='fit-source', group_by=['scene'])):
            with self.subTest(args=args):
                self.assertTrue(validator.is_valid(args))
                agent_api.validate_arguments(NAME, args, version=2)
                if 'unit' in args:
                    with self.assertRaises(agent_api.AgentAPIError):
                        agent_api.validate_arguments(NAME, args, version=1)
        for args in ([{k:v for k,v in ARGS.items() if k != key} for key in ARGS] +
                     [dict(ARGS, unit='case-row'), dict(ARGS, unit='fit-case', interval_method='paired-t'),
                      dict(ARGS, unit='fit-source'), dict(ARGS, unit='fit-case', group_by=['scene']),
                      dict(ARGS, expected_report_sha256='a'*64+'\n'), dict(ARGS, candidate_prefix='bad/'),
                      dict(ARGS, group_by=['scene','scene']), dict(ARGS, detail='logs'),
                      dict(ARGS, execute=True), dict(benchmark='score', detail='full')]):
            with self.subTest(args=args):
                self.assertFalse(validator.is_valid(args))
                with self.assertRaises(agent_api.AgentAPIError):
                    agent_api.validate_arguments(NAME, args, version=2)


class PairedIntervals(SeedFixture, Served):
    def client(self):
        return agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)

    def test_benchmark_only_labels_the_original_case_read_and_preserves_v1(self):
        self.prepare()
        args = dict(benchmark='score')
        old = self.ok('intervals', args, self.reader['token'])
        self.assertNotIn('unit', old)
        client = self.client()
        self.assertEqual(client.selected_contracts()[NAME], 2)
        answer = client.call(NAME, args)['result']
        self.assertEqual(answer, client.call(NAME, dict(args, unit='case-row'))['result'])
        self.assertEqual(answer.pop('unit'), 'case-row')
        self.assertIn('within', answer.pop('scope'))
        self.assertEqual(answer, old)
        status, refusal = self.call('intervals', ARGS, self.reader['token'])
        self.assertEqual((status,refusal['code']), (400,'invalid'))

    def test_inspect_only_matches_recorded_seeds_and_expands_the_same_evidence(self):
        self.prepare()
        before = self.runs()
        client = self.client()
        for unit in ('fit','fit-case'):
            args = dict(ARGS, unit=unit)
            report = v1.uncertainty(self.folder, 'error', v1.pair_seeds('score','base-','try-'), unit=unit)
            response = client.call('project_intervals', args)
            self.assertEqual(response['status'], 200, response)
            result = response['result']
            for key in ('unit','units','status','contrast','estimate','interval','issues','warnings','independence'):
                self.assertEqual(result[key], report[key])
            self.assertEqual(result['seeds'], [3,17])
            self.assertEqual(result['units'], 2)
            self.assertNotIn('report', result)
            self.assertNotIn('pairs', result)
            self.assertNotIn('intervals', result)
            self.assertEqual(result.get('axes'), report.get('axes'))
            guard = result['report_sha256']
            full = dict(args, detail='full', expected_report_sha256=guard)
            detail = client.call(NAME, full)['result']
            for wrong in (dict(detail, unit='case-row'), dict(detail, metric={'id':'other'}),
                          dict(detail, report=dict(report, warnings=[] if report['warnings'] else ['extra'])),
                          dict(detail, candidate_prefix='other'), dict(detail, report_sha256='b'*64),
                          dict(detail, independence='verified'), dict(detail, units=12),
                          dict(detail, warnings=None), dict(detail, status='incomplete')):
                with patch.object(client, '_request', return_value=dict(status=200, result=wrong)):
                    with self.assertRaises(agent_api.AgentAPIError) as refused:
                        client.call(NAME, full)
                    self.assertEqual(refused.exception.code, 'transport')
            self.assertEqual(detail.pop('report'), report)
            self.assertEqual(detail, result)
            self.assertNotIn(str(self.folder), json.dumps(detail))
            with v1.Project(self.folder) as project:
                self.assertEqual(project.call('intervals', **args), result)
            stale = client.call(NAME, dict(full, baseline_prefix='try-', candidate_prefix='base-'))
            self.assertEqual((stale['status'], stale['result']['code']), (409,'stale'))
        with self.assertRaisesRegex(ProjectError, 'credential'):
            self.host.service.call('intervals', ARGS, dict(kind='agent', scopes=[]), contract_version=2)
        self.assertEqual(self.runs(), before)
        self.assertFalse(self.activity())

    def test_shared_training_retains_warning_and_withholds_interval(self):
        self.prepare(shared=True)
        report = self.client().call(NAME, ARGS)['result']
        self.assertEqual(report['status'], 'descriptive')
        self.assertIsNone(report['interval'])
        self.assertEqual(report['shared_training_run_count'], 2)
        self.assertIn('Shared training', ' '.join(report['issues']))

    def test_null_measurement_withholds_fit_estimate_and_keeps_reason_for_detail(self):
        score = (self.code/'score.py').read_text()
        self.write_code('score.py', score.replace("metric = 'unknown-metric'", '''
if arguments.name == 'try-a':
    values[0].update(value=None, reason='failed reading')
metric = 'unknown-metric' '''))
        self.prepare()
        client = self.client()
        result = client.call(NAME, ARGS)['result']
        self.assertEqual((result['status'], result['units'], result['pair_count']), ('incomplete', 0, 2))
        self.assertEqual(result['missing'], 1)
        self.assertIsNone(result['interval'])
        self.assertIsNone(result['estimate'])
        self.assertTrue(result['issues'])
        self.assertNotIn('failed reading', json.dumps(result))
        full = client.call(NAME, dict(ARGS, detail='full', expected_report_sha256=result['report_sha256']))
        self.assertIn('failed reading', json.dumps(full['result']['report']))

    def test_missing_subject_never_falls_back_to_case_intervals(self):
        self.prepare(held='try-b')
        result = self.client().call(NAME, ARGS)
        self.assertEqual((result['status'], result['result']['code']), (400,'invalid'))
        self.assertNotIn('intervals', result['result'])
