"""A replay answers questions about files and runs independently of scientific claims."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import agent_api
from test_tuldok_project_assessment import policy
from test_tuldok_project_cli import run
from test_tuldok_project_http import Served
from tuldok_project import v1
from tuldok_project.study_findings import findings


STUDY = dict(question='Was the objective met?', outcome='Yes.', evidence='See the report.',
             limitation='Validation only.', next_experiment='Measure transfer.')
STEP, CONTROL, SCORE = 'steps/gpu-one', 'steps/gpu-two', 'benchmarks/score'


class StudyFindings(Served):
    def save(self, targets):
        self.project = self.enterContext(v1.Project(self.folder))
        note = self.folder / 'notes/panel.md'
        note.parent.mkdir(exist_ok=True)
        note.write_text(self.project.handoff(targets, note=note.name, study=STUDY))
        key = self.project.saved_case(note=note.name)['study']['checksum']
        self.choice = dict(note=note.name, check=key, receipt_only=True)
        self.cmd = ['saved-case', self.folder, '--note', note.name, '--check', key, '--receipt-only']

    def test_cli_and_agent_distinguish_a_reproduced_miss_from_an_author_claim(self):
        criteria = policy()
        criteria['objectives'][1]['at_most'] = 0
        self.edit(SCORE, lambda d: d.update(assessment=criteria))
        self.commit('Set a strict goal before measuring.')
        plan = self.build(SCORE)['plan_id']
        self.save([SCORE])
        before = self.runs(), self.products()
        args = dict(self.choice, from_plans=[plan])
        cli = run(*self.cmd, '--from-plan', plan)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        result = self.project.saved_case(**args)
        self.assertEqual(json.loads(cli.stdout), result)
        client = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        client.bootstrap()
        self.assertEqual(client.call('project.saved_case', args)['result'], result)
        receipt = result['receipt']
        facts = receipt['findings']
        self.assertEqual(set(facts), v1.StudyFindings.__required_keys__)
        self.assertEqual(facts, dict(coverage='matched', producers='cited', producer_scope='checked',
                                     objectives='missed', interpretation='unchecked'))
        self.assertNotIn('Yes.', cli.stdout)
        for change in (dict(findings=dict(facts, objectives='met')), dict(findings=dict(facts, producers='mixed')),
                       dict(findings=dict(facts, interpretation='verified')), dict(producers={'unknown': 1}),
                       dict(objectives={'unknown': 1}), dict(findings=None), dict(producers={}),
                       dict(pending_producers={'different-run': 1}), dict(producers={'cited-run': 1000})):
            reply = dict(result, receipt=dict(receipt, **change))
            with self.subTest(change=change), patch.object(client, '_request', return_value=dict(status=200, result=reply)):
                with self.assertRaises(agent_api.AgentAPIError):
                    client.call('project.saved_case', args)
        older = dict(result, receipt={k: v for k, v in receipt.items() if k != 'findings'})
        with patch.object(client, '_request', return_value=dict(status=200, result=older)):
            self.assertEqual(client.call('project.saved_case', args)['result'], older)
        self.assertEqual((self.runs(), self.products()), before)

    def test_mixed_producers_matched_then_different_outputs_and_missing_results(self):
        self.write_code('hold.py', """import os, pathlib, sys
pathlib.Path(sys.argv[2], 'times.json').write_text(os.environ.get('VALUE', 'original'))
""")
        self.commit('Write the selected value.')
        self.build(STEP)
        self.build(CONTROL)
        self.save([STEP, CONTROL])
        for value, coverage in [('original', 'matched'), ('changed', 'different')]:
            path = Path(self.products(STEP)[0]['directory'], 'times.json')
            raw = path.read_bytes()
            path.unlink()
            pending = self.project.saved_case(**self.choice)['receipt']['findings']
            self.assertEqual(pending['coverage'], 'unchecked')
            self.assertEqual(pending['producer_scope'], 'available')
            self.assertEqual(pending['objectives'], 'undeclared')
            self.assertTrue(self.build(STEP, extra_env={'VALUE': value})['ok'])
            path.write_bytes(raw)
            facts = self.project.saved_case(**self.choice)['receipt']['findings']
            self.assertEqual(facts, dict(coverage=coverage, producers='mixed', producer_scope='checked',
                                         objectives='undeclared', interpretation='unchecked'))

    def test_receipt_requires_exactly_one_checked_study(self):
        self.build(STEP)
        self.save([STEP])
        for extra in (['--text'], ['--history'], ['--view'], ['--followup', '1'], ['--offset', '0'],
                      ['--from-plan', 'a'*32, '--against-plan', 'b'*32]):
            refused = run(*self.cmd, *extra)
            self.assertNotEqual(refused.returncode, 0)
            self.assertFalse(refused.stdout)
        self.assertNotEqual(run('saved-case', self.folder, '--receipt-only').returncode, 0)
        changed = run(*self.cmd[:-2], '0'*64, '--receipt-only')
        self.assertIn('Read the selected note again', changed.stderr)
        self.assertFalse(changed.stdout)


class OutcomeBoundaries(TestCase):
    def test_no_objective_pass_from_partial_unmatched_or_unknown_evidence(self):
        for coverage, rules, outcome in (
                ('matched', {}, 'undeclared'),
                ('matched', {'met': 2}, 'met'),
                ('matched', {'met': 1, 'pending': 1}, 'unevaluable'),
                ('matched', {'incomplete': 1}, 'unevaluable'),
                ('matched', {'unrecognized': 1}, 'unevaluable'),
                ('matched', {'missed': 1, 'incomplete': 1}, 'missed'),
                ('unchecked', {'met': 1}, 'unverified'),
                ('different', {'met': 1}, 'unverified')):
            with self.subTest(coverage=coverage, rules=rules):
                facts = findings(dict(coverage=dict(validation=coverage), producers={}, objectives=rules))
                self.assertEqual(facts['objectives'], outcome)
                self.assertEqual(facts['producers'], 'unknown')
                self.assertEqual(facts['interpretation'], 'unchecked')
