"""Exact portable discovery; finding an authored preview neither checks nor runs it."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import subprocess
from unittest.mock import patch
import unittest

import test_decision_proposal as proposals
from tuldok_project import __main__ as cli, decision_proposal, decision_proposal_index as index, snapshot, v1


class DecisionProposalIndexTests(unittest.TestCase):
    def setUp(self):
        self.fixture = proposals.DecisionProposalTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.project = self.fixture.project
        self.proposal = decision_proposal.preview(**self.fixture.selection)

    def test_committed_scoped_regular_proposals_only(self):
        write = self.fixture.write
        write('notes/zeta.json', self.proposal | {'next_test': 'An authored test: café.'})
        write('notes/alpha.json', self.proposal | {'question': '🔬' * 300})
        write('notes/other-project.json', self.proposal | {'project': {'id': 'b' * 32, 'path': '.'}})
        write('notes/nested/hidden.json', self.proposal)
        write('notes/Uppercase.json', self.proposal)
        write('notes/malformed.json', '{"format":null}')
        write('notes/unrelated.json', {'private': 'not a proposal'})
        (self.project / 'notes/link.json').symlink_to('zeta.json')
        self.fixture.write('../outside.json', self.proposal)
        revision = self.fixture.commit('Save named and unselected notes')
        write('notes/alpha.json', self.proposal | {'question': 'Dirty question must not be found.'})
        self.fixture.write('notes/extra-untracked.json', self.proposal)
        before = self.fixture.git('status', '--porcelain')
        with patch.object(decision_proposal, 'reopen', side_effect=AssertionError('checked a source')), patch.object(
                decision_proposal, '_original', side_effect=AssertionError('checked a claim')):
            result = index.list_proposals(self.project, revision=revision)
        self.assertEqual(self.fixture.git('status', '--porcelain'), before)
        self.assertEqual(result['state'], 'authored-unchecked')
        self.assertEqual(result['revision'], revision)
        self.assertEqual(result['project']['id'], self.fixture.id)
        self.assertFalse(result['scientific_verification'])
        self.assertFalse(result['truncated'])
        self.assertEqual([x['name'] for x in result['proposals']], ['alpha', 'zeta'])
        first, second = result['proposals']
        self.assertEqual(len(first['question']), index._PREVIEW_CHARS)
        self.assertTrue(first['preview_truncated'])
        self.assertEqual(second, {'name': 'zeta', 'path': 'notes/zeta.json', 'note': 'zeta.json',
                                  'blob': self.fixture.git('rev-parse', f'{revision}:étude/notes/zeta.json'),
                                  'question': self.proposal['question'], 'next_test': 'An authored test: café.',
                                  'preview_truncated': False})
        self.assertNotIn('rationale', first)

    def test_real_git_identity_and_missing_history_refuse(self):
        revision = self.fixture.base
        with self.assertRaisesRegex(decision_proposal.Refused, 'project-mismatch'):
            index.list_proposals(self.project, revision=revision, expected_project='f' * 32)
        with self.assertRaisesRegex(decision_proposal.Refused, 'unknown-commit'):
            index.list_proposals(self.project, revision='0' * 40)
        with self.assertRaisesRegex(decision_proposal.Refused, 'invalid-revision'):
            index.list_proposals(self.project, revision='HEAD')

    def test_candidate_and_tree_caps_make_omission_visible(self):
        for n in range(7):
            self.fixture.write(f'notes/a-{n}.json', {'placeholder': n})
        self.fixture.write('notes/zzz.json', self.proposal)
        revision = self.fixture.commit('Place a proposal after unrelated JSON')
        with patch.object(index, '_MAX_CANDIDATES', 2):
            result = index.list_proposals(self.project, revision=revision)
        self.assertTrue(result['truncated'])
        self.assertEqual(result['proposals'], [])
        with patch.object(index, '_MAX_TREE_BYTES', 80):
            result = index.list_proposals(self.project, revision=revision)
        self.assertTrue(result['truncated'])
        self.assertEqual(result['proposals'], [])

    def test_missing_regular_blob_marks_listing_incomplete(self):
        self.fixture.write('notes/a.json', self.proposal | {'question': 'A unique missing blob.'})
        self.fixture.write('notes/b.json', self.proposal)
        revision = self.fixture.commit('Save competing authored proposals')
        missing = self.fixture.git('rev-parse', f'{revision}:étude/notes/a.json')
        (self.fixture.repo / '.git' / 'objects' / missing[:2] / missing[2:]).unlink()
        result = index.list_proposals(self.project, revision=revision)
        self.assertTrue(result['truncated'])
        self.assertEqual([item['name'] for item in result['proposals']], ['b'])

    def test_public_list_reuses_target_aware_decoder_without_checking(self):
        self.fixture.target_fixture()
        self.fixture.write('notes/target.json', decision_proposal.preview(**self.fixture.selection))
        revision = self.fixture.commit('Save targeted authored proposal')
        output = io.StringIO()
        args = ('decision-proposal', 'list', str(self.project), '--revision', revision)
        with patch.object(cli, '_database_command', side_effect=AssertionError('opened managed surface')), patch.object(
                decision_proposal, 'reopen', side_effect=AssertionError('checked a proposal')):
            with redirect_stdout(output):
                self.assertEqual(cli.main(args), 0)
            result = json.loads(output.getvalue())
            self.assertEqual(result, v1.list_decision_proposals(self.project, revision=revision))
        self.assertEqual([item['name'] for item in result['proposals']], ['target'])
        self.assertEqual(result['state'], 'authored-unchecked')
        self.assertNotIn('target', result['proposals'][0])  # No implied prepared target.
        self.assertIn('not instructions', result['notice'])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as found:
            cli.main(args[:-2])
        self.assertEqual(found.exception.code, 2)
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main((*args[:-1], '0' * len(revision))), 1)
        self.assertEqual(error.getvalue(), '')
        self.assertEqual(json.loads(output.getvalue()), {'error': {
            'code': 'unknown-commit', 'next_action': 'Restore the exact commit from a trusted project history, then retry.'}})
        self.assertEqual(self.fixture.git('status', '--porcelain'), '')

    def test_bounded_note_bytes_skip_only_reported_omissions(self):
        self.fixture.write('notes/first.json', b'a' * (decision_proposal.NOTE_LIMIT + 1))
        self.fixture.write('notes/next.json', self.proposal)
        revision = self.fixture.commit('Include oversized note and normal proposal')
        result = index.list_proposals(self.project, revision=revision)
        self.assertTrue(result['truncated'])
        self.assertEqual([item['name'] for item in result['proposals']], ['next'])
        real = snapshot.read_blobs
        with patch.object(index, '_MAX_BLOB_BYTES', 1), patch.object(snapshot, 'read_blobs', wraps=real) as blobs:
            result = index.list_proposals(self.project, revision=revision)
        self.assertTrue(result['truncated'])
        self.assertEqual(result['proposals'], [])
        blobs.assert_called_once()
        self.assertEqual(blobs.call_args.args[1], {})

    def test_fresh_clone_opens_selected_row_without_rewriting_a_path(self):
        self.fixture.target_fixture()
        self.fixture.write('notes/next-experiment.json', v1.preview_decision_proposal(**self.fixture.selection))
        revision = self.fixture.commit('Commit a proposal for the next agent')
        clone = self.fixture.root / 'fresh'
        subprocess.run(['git', 'clone', '-q', self.fixture.repo.as_uri(), str(clone)], check=True)
        project = clone / self.project.name
        listed = v1.list_decision_proposals(project, revision=revision)
        selected, = listed['proposals']
        self.assertEqual(listed['state'], 'authored-unchecked')
        opened = v1.open_decision_proposal(project, selected['note'], revision=listed['revision'])
        self.assertEqual(selected['name'], 'next-experiment')
        self.assertEqual(selected['path'], 'notes/next-experiment.json')
        self.assertEqual(opened['proposal_source']['blob'], selected['blob'])
        self.assertEqual(opened['proposal']['rationale'], self.fixture.selection['rationale'])
        self.assertEqual(opened['prepared_target']['reference'], 'steps/next')
        self.assertEqual(opened['prepared_target']['state'], 'ready-for-preview')
        self.assertFalse(opened['scientific_verification'])


if __name__ == '__main__':
    unittest.main()
