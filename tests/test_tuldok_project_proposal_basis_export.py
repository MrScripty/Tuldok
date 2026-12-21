"""Report whether the named basis can travel; do not reopen or assess a proposal."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from test_decision_proposal import DecisionProposalTests
from test_tuldok_project_offline_export import GUARD
from test_next_test_decision_rule import valid
import test_tuldok_project_saved_comparison_export as saved_fixture
from tuldok_project import decision_proposal, export_evidence, snapshot, v1

ROOT = Path(__file__).resolve().parents[1]


class ProposalBasisExport(unittest.TestCase):
    def setUp(self):
        self.fixture = DecisionProposalTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        # This is an authored notes-only toy, not a runnable export.
        # Keep the real split code root without asking the export to stage code.
        d = self.fixture
        manifest = dict(d.manifest)
        manifest.pop('code_paths')
        d.write('tuldok.json', manifest)
        d.write('notes/inputs.csv', 'group,label\na,2\nb,3\n')
        d.base = d.commit('Pin the notes-only project with its split code root')
        d.selection.update(revision=d.base, inputs=[dict(scope='project', path='notes/inputs.csv')])

    def test_cli_and_sdk_report_the_same_basis_custody_only(self):
        d = self.fixture
        delivery = d.saved()
        env = {key: value for key, value in os.environ.items() if not key.startswith(('TULDOK_', 'PG'))}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        for current_only, state, cue in (
                (True, 'omitted', 'Choose Git history to carry the proposal basis.'),
                (False, 'included', 'Reopen the proposal separately to check the cited files.')):
            with self.subTest(current_only=current_only):
                preview = v1.preview(d.project, current_only=current_only)
                cli = subprocess.run([sys.executable, '-B', '-c', GUARD, 'cli', str(d.project),
                                      'snapshot' if current_only else 'history'],
                                     env=env, cwd=d.repo, capture_output=True, text=True, check=True)
                self.assertEqual(cli.stderr, '')
                self.assertEqual(json.loads(cli.stdout), preview)
                self.assertEqual(preview['revision'], delivery)
                self.assertEqual(preview['comparisons'], [])
                self.assertFalse(preview['incomplete'])
                self.assertEqual(preview['warnings'][0].startswith('A snapshot omits cited revisions.'), current_only)
                warning, = [word for word in preview['warnings'] if word.startswith('Decision proposal')]
                self.assertIn(f'{d.project.name}/notes/proposal.json cites {d.base}', warning)
                self.assertIn(f'basis revision {state}. {cue}', warning)
                self.assertIn('Citation metadata only; proposal and evidence unchecked.', warning)
                self.assertIn(warning, preview['inventory'])
                self.assertNotIn(d.proposal['question'], preview['inventory'])
                self.assertEqual(d.git('status', '--porcelain'), '')

        # Delivery Git object exists, but its proposal basis isn't reachable here.
        shallow = d.root / 'shallow'
        d.git('clone', '-q', '--depth=1', d.repo.as_uri(), str(shallow))
        result = v1.preview(shallow / d.project.name)
        self.assertEqual(result['revision'], delivery)
        self.assertIn(f'1 cited revision unavailable in this history, including {d.base}', result['warnings'][0])
        warning, = [word for word in result['warnings'] if word.startswith('Decision proposal')]
        self.assertIn('basis revision unavailable. Supply the missing source history', warning)

    def test_included_proposal_basis_does_not_claim_linked_report_will_travel(self):
        d = saved_fixture.SavedReportExport()
        d.setUp()
        self.addCleanup(d.doCleanups)
        # Retain the report's evidence in a donor-only Git branch. The separate
        # delivery includes a basis with the report bytes but not that branch.
        d.git('branch', 'reviewed-prior', d.a)
        d.git('checkout', '--orphan', 'delivery')
        d.put('notes/prior.json', d.report)
        d.put('notes/rule.json', valid())
        basis = d.commit()
        selection = dict(directory=d.project, revision=basis, question='Which prior work applies?',
                         rationale='Synthetic retained evidence only.', next_test='Inspect context separately.',
                         rule='notes/rule.json', evidence=[{'scope': 'project', 'path': 'notes/rule.json'}],
                         inputs=[{'scope': 'project', 'path': 'benchmarks/baseline.json'}])
        d.put('notes/linked.json', v1.preview_decision_proposal(**selection, comparison_report='notes/prior.json'))
        d.put('notes/no-link.json', v1.preview_decision_proposal(**selection))
        (d.project / 'notes/prior.json').unlink()
        d.report_path.unlink()
        delivery = d.commit()
        d.git('checkout', '--detach', delivery)
        self.assertEqual(v1.open_decision_proposal(d.project, 'linked.json', revision=delivery)
                         ['original']['comparison_report']['state'], 'checked')

        cue = 'this preview did not check whether that revision will travel.'
        for only_tree in (False, True):
            with (patch.object(snapshot, '_git', wraps=snapshot._git) as calls,
                  patch.object(decision_proposal, '_original', side_effect=AssertionError('must not open a proposal'))):
                preview = d.guarded_preview(d.project, only_tree)
                # The public CLI and SDK are also exercised in independent
                # processes by guarded_preview; instrument this process's same owner.
                self.assertEqual(preview, v1.preview(d.project, current_only=only_tree))
                self.assertFalse(any(d.a in arg for call in calls.call_args_list for arg in call.args[2:]))
            linked, = [word for word in preview['warnings'] if '/notes/linked.json ' in word]
            no_link, = [word for word in preview['warnings'] if '/notes/no-link.json ' in word]
            self.assertNotIn(cue, no_link)
            self.assertTrue(not preview['incomplete'] and not preview['comparisons'])
            if only_tree:
                self.assertNotIn(cue, linked)
                self.assertIn('basis revision omitted', linked)
            else:
                self.assertIn('basis revision included', linked)
                self.assertIn('Its linked comparison may require another evidence revision; ' + cue, linked)
                self.assertNotIn(d.a, preview['inventory'])

        bundle = d.root / 'delivery.bundle'
        v1.export(d.project, bundle, reviewed=d.guarded_preview(d.project))
        recipient = d.root / 'recipient'
        d.git('clone', '-q', bundle, recipient)
        d.git('remote', 'remove', 'origin', directory=recipient)
        self.assertEqual(d.git('rev-parse', 'HEAD', directory=recipient), delivery)
        result = v1.open_decision_proposal(recipient / 'nested/project', 'linked.json', revision=delivery)
        self.assertEqual(result['original']['state'], 'checked')
        self.assertEqual(result['original']['comparison_report']['state'], 'unavailable')
        self.assertEqual(result['original']['comparison_report']['attempted_revision'], d.a)
        self.assertFalse(result['scientific_verification'])

    def test_only_bounded_selected_project_notes_count_as_proposal_basis(self):
        d = self.fixture
        d.saved()
        d.write('outside.json', d.proposal)  # Identical blob; path scope still matters.
        d.write('../other/notes/copy.json', d.proposal)
        d.write('notes/foreign.json', dict(d.proposal, project={'id': 'b' * 32, 'path': d.project.name}))
        d.write('notes/old-location.json', dict(d.proposal, project={'id': d.id, 'path': 'old/path'}))
        d.write('notes/malformed.json', dict(d.proposal, basis_revision='origin/HEAD'))
        oversized = deepcopy(d.proposal)
        d.write('notes/oversized.json', json.dumps(oversized) + ' ' * decision_proposal.NOTE_LIMIT)
        d.write('notes/nested/copy.json', d.proposal)
        (d.project / 'notes/link.json').symlink_to('proposal.json')
        delivery = d.commit('Commit selected, unrelated and unavailable forms')
        inventory = {}
        snapshot.CommitFiles(d.repo, delivery, None, inventory=inventory)
        d.write('notes/proposal.json', '{"private_working_note": true}')

        matches, notices, found = [], [], []
        with (patch.object(snapshot, 'read_blobs', wraps=snapshot.read_blobs) as batch,
              patch.object(decision_proposal, '_original', side_effect=AssertionError('must not check sources')),
              patch.object(decision_proposal, '_revision', side_effect=AssertionError('must not open a proposal'))):
            records, incomplete = export_evidence.review(
                d.repo, d.id, inventory, d.project.name, '.', notices,
                saved_reports=found, proposal_bases=matches)
        batch.assert_called_once()
        self.assertEqual(records, [])
        self.assertFalse(incomplete)
        self.assertEqual(notices, [])
        self.assertEqual(found, [])
        self.assertEqual(matches, [
            dict(path=f'{d.project.name}/notes/proposal.json', revision=d.base, linked_comparison=False),
            dict(path=f'{d.project.name}/notes/nested/copy.json', revision=d.base, linked_comparison=False),
        ])


if __name__ == '__main__':
    unittest.main()
