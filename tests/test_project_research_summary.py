"""Discover one author's decision without claiming to have checked their evidence."""
from unittest.mock import patch

import agent_api
from test_tuldok_project_http import Served
from tuldok_project import receipt_review, v1
from tuldok_project.errors import ProjectError


STUDY = dict(question='Does the intervention work?', outcome='Undetermined.',
             evidence='One run.', limitation='Shared cases.', next_experiment='Draw new cases.')


class ResearchSummary(Served):
    def setUp(self):
        super().setUp()
        self.client = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        self.client.bootstrap()
        self.note = self.folder / 'notes/validation-case.md'
        self.note.parent.mkdir(exist_ok=True)

    def summary(self, **options):
        reply = self.client.call('project.summary', dict(research=options))
        self.assertEqual(reply['status'], 200, reply)
        return reply['result']

    def test_opt_in_preserves_v1_and_never_searches_for_other_sources(self):
        self.assertEqual(self.client.selected_contracts()['project.summary'], 2)
        with patch.object(receipt_review, 'discover', side_effect=AssertionError):
            plain = self.client.call('project.summary', {})['result']
            self.assertNotIn('research', plain)
            self.assertEqual(self.call('summary', {}, self.reader['token']), (200, plain))
            self.assertEqual(self.call('summary', {'research': {}}, self.reader['token'])[0], 400)
            with self.assertRaisesRegex(ProjectError, 'credential'):
                self.host.service.call('summary', {'research': {}}, dict(kind='agent', scopes=[]),
                                       contract_version=2)
        self.write_code('HANDOFF.md', 'Private root handoff.')
        self.note.with_name('other.md').write_text('Unrelated note.')
        summary = self.summary()
        self.assertEqual(summary.pop('research'), dict(state='absent', path=self.note.name))
        self.assertEqual(summary, plain)
        for args in ({'research': {'include_handoff': True}}, {'research': {'note': '../other.md'}},
                     {'research': {}, 'workspace': 'overview'}, {'research': None}):
            with self.assertRaises(agent_api.AgentAPIError):
                self.client.call('project.summary', args)

    def test_broken_or_missing_selection_never_becomes_an_absent_default(self):
        self.note.write_text('Missing original receipt.')
        for name in (None, 'missing.md', self.note.name):
            args = {} if name is None else {'note': name}
            result = self.client.call('project.summary', dict(research=args))
            self.assertGreaterEqual(result['status'], 400)
            self.assertNotIn('research', result['result'])
        self.note.unlink()
        self.note.symlink_to('other.md')
        self.assertEqual(self.client.call('project.summary', dict(research={}))['status'], 404)

    def test_named_selection_matches_the_same_note_and_refuses_changed_evidence(self):
        self.build('steps/gpu-one')
        before = self.runs()
        named = self.note.with_name('named.md')
        with v1.Project(self.folder) as project:
            self.note.write_text(project.handoff(['steps/gpu-one'], study=dict(STUDY, outcome='Other.')))
            named.write_text(project.handoff(['steps/gpu-one'], study=STUDY, note=named.name))
            summary = self.summary(note=named.name)
            local = project.call('summary', research=dict(note=named.name))
            self.assertEqual(summary, dict(local, worker='running'))
        result = summary['research']
        self.assertEqual(result['author'], STUDY)
        self.assertEqual(result['state'], 'unchecked')
        self.assertEqual(result['kind'], 'study')
        self.assertEqual(result['validation'], ['steps/gpu-one'])
        self.assertEqual(result['cited_run_count'], 1)
        self.assertNotIn('cited_runs', result)
        check = result['verify']
        self.assertEqual(check['note'], named.name)
        for wrong in (dict(result, state='matched'), dict(result, path=self.note.name),
                      dict(result, verify=dict(check, note=self.note.name)),
                      dict(result, verify=dict(check, history=True)), dict(result, author={'outcome': 'Only'}),
                      dict(path=named.name, state='absent')):
            reply = dict(status=200, result=dict(summary, research=wrong))
            with patch.object(self.client, '_request', return_value=reply):
                with self.assertRaises(agent_api.AgentAPIError) as error:
                    self.client.call('project.summary', dict(research=dict(note=named.name)))
                self.assertEqual(error.exception.code, 'transport')
        checked = self.client.call('project.saved_case', check)['result']['study']
        self.assertEqual(checked['comparison']['state'], 'matched')
        self.assertEqual(checked['checksum'], check['check'])
        named.write_bytes(self.note.read_bytes())
        stale = self.client.call('project.saved_case', check)
        self.assertEqual((stale['status'], stale['result']['code']), (409, 'stale'))
        self.assertEqual(self.runs(), before)
