"""One bounded receipt must preserve adverse evidence and distinguish output identity from a claim."""
import hashlib
from pathlib import Path
from unittest.mock import patch

import agent_api
from test_tuldok_project_assessment import policy
from test_tuldok_project_http import Served
from tuldok_project import v1
from tuldok_project.errors import ProjectError


NAME = 'project.saved_case'
STEP = 'steps/gpu-one'
STUDY = dict(question='Does it repeat?', outcome='Inconclusive.', evidence='One run.',
             limitation='Few cases.', next_experiment='Change the seed.')


class StudyCheck(Served):
    def setUp(self):
        super().setUp()
        self.client = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        self.client.bootstrap()

    def test_compatibility_and_refusals(self):
        self.assertEqual(self.client.selected_contracts()[NAME], 2)
        args = dict(check='a'*64, receipt_only=True)
        self.assertEqual(self.call('saved_case', args, self.reader['token'])[0], 400)
        for bad in ({'receipt_only': True}, {'expected_report_sha256': 'a'*64}, dict(args, view=True),
                    dict(args, followup=1), dict(args, history=True), dict(args, receipt_only=None),
                    dict(args, expected_report_sha256='b'*64), dict(args, from_plans=['c'*32], against_plans=['d'*32])):
            with self.assertRaises(agent_api.AgentAPIError):
                self.client.call(NAME, bad)
        with self.assertRaisesRegex(ProjectError, 'credential'):
            self.host.service.call('saved_case', args, dict(kind='agent', scopes=[]), contract_version=2)

    def test_pinned_receipt_matches_full_then_refuses_changed_report_and_note(self):
        self.build(STEP)
        note = self.folder / 'notes/result.md'
        note.parent.mkdir(exist_ok=True)
        project = self.enterContext(v1.Project(self.folder))
        note.write_text(project.handoff([STEP], note=note.name, study=STUDY))
        key = project.saved_case(note=note.name)['study']['checksum']
        selection = dict(note=note.name, check=key)
        before = self.runs()
        full = self.client.call(NAME, selection)['result']
        args = dict(selection, receipt_only=True)
        result = self.client.call(NAME, args)['result']
        self.assertEqual(result, project.saved_case(**args))
        self.assertEqual(set(result), {'path', 'decision', 'receipt'})
        receipt = result['receipt']
        report = full['study']['comparison']
        self.assertEqual(receipt['files_state'], 'matched')
        self.assertEqual(receipt['file_count'], len(report['files']))
        self.assertEqual(receipt['receipt_check'], report['receipt_check'])
        self.assertEqual(receipt['producers'], {'cited-run': 1})
        self.assertEqual(receipt['coverage'], report['coverage'])
        self.assertEqual(receipt['report_sha256'], hashlib.sha256(agent_api.encoded(full)).hexdigest())
        expand = dict(selection, expected_report_sha256=receipt['report_sha256'])
        self.assertEqual(self.client.call(NAME, expand)['result'], full)
        with patch.object(self.client, '_request', return_value=dict(status=200, result=dict(full, path='bad.md'))):
            with self.assertRaises(agent_api.AgentAPIError):
                self.client.call(NAME, expand)
        for bad in (dict(receipt, checksum='a'*64), dict(receipt, files_state='different'),
                    dict(receipt, report_sha256='invalid'), dict(receipt, pending_producers={'cited-run': 1})):
            with patch.object(self.client, '_request', return_value=dict(status=200, result=dict(result, receipt=bad))):
                with self.assertRaises(agent_api.AgentAPIError):
                    self.client.call(NAME, args)
        product = self.products(STEP)[0]
        path = Path(product['directory'], 'times.json')
        original = path.read_bytes()
        path.unlink()
        missing = self.client.call(NAME, args)['result']['receipt']
        self.assertEqual(missing['files_state'], 'needs-build')
        self.assertFalse(missing['receipt_check']['all_files_matched'])
        self.assertEqual(missing['file_count'], 0)
        self.assertEqual(missing['pending_producers'], {})
        for invalid in (None, {'unknown': 1}, {'different-run': True}, {'cited-run': 0}):
            bad = dict(missing, pending_producers=invalid)
            with patch.object(self.client, '_request', return_value=dict(status=200, result=dict(result, receipt=bad))):
                with self.assertRaises(agent_api.AgentAPIError):
                    self.client.call(NAME, args)
        older = {k: v for k, v in missing.items() if k != 'pending_producers'}
        with patch.object(self.client, '_request', return_value=dict(status=200, result=dict(result, receipt=older))):
            self.assertEqual(self.client.call(NAME, args)['result']['receipt'], older)
        self.assertGreater(missing['plan_counts']['build'], 0)
        stale = self.client.call(NAME, expand)
        self.assertEqual((stale['status'], stale['result']['code']), (409, 'stale'))
        path.write_bytes(original)
        note.write_text(project.handoff([STEP], note=note.name, study=dict(STUDY, outcome='Changed.')))
        self.assertEqual(self.client.call(NAME, args)['result']['code'], 'stale')
        self.assertEqual(self.runs(), before)

    def test_partial_receipt_shows_only_available_validation_producers(self):
        other = 'steps/gpu-two'
        self.build(STEP)
        self.build(other)
        note = self.folder / 'notes/validation-case.md'
        note.parent.mkdir(exist_ok=True)
        with v1.Project(self.folder) as project:
            note.write_text(project.handoff([STEP, other], study=STUDY))
            key = project.saved_case()['study']['checksum']
        Path(self.products(other)[0]['directory'], 'times.json').unlink()
        answer = self.client.call(NAME, dict(check=key, receipt_only=True))
        receipt = answer['result']['receipt']
        self.assertEqual(receipt['pending_producers'], {'cited-run': 1})
        self.assertEqual(receipt['producers'], {})
        self.assertEqual(receipt['coverage']['validation'], 'unchecked')
        self.assertFalse(receipt['receipt_check']['all_files_matched'])

    def test_matched_observations_do_not_hide_a_failed_objective(self):
        criteria = policy()
        criteria['objectives'][1]['at_most'] = 0
        self.edit('benchmarks/score', lambda d: d.update(assessment=criteria))
        self.commit('Set a strict objective before training.')
        self.build_all()
        self.note = self.folder / 'notes/validation-case.md'
        self.note.parent.mkdir(exist_ok=True)
        with v1.Project(self.folder) as project:
            self.note.write_text(project.handoff(['benchmarks/score'], study=STUDY))
            key = project.saved_case()['study']['checksum']
        answer = self.client.call(NAME, dict(check=key, receipt_only=True))
        receipt = answer['result']['receipt']
        self.assertTrue(receipt['receipt_check']['all_files_matched'])
        self.assertEqual(receipt['files_state'], 'matched')
        self.assertGreater(receipt['objectives']['missed'], 0)
        self.assertGreater(receipt['count_checks']['matched'], 0)
