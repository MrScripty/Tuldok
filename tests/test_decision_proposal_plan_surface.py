"""Driver-free service seam tests; existing exhaustive Reads exercises actual PostgreSQL."""
import ast
from contextlib import nullcontext
import json
from hashlib import sha256
from os import path as os_path
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import jsonschema
from tuldok_project import decision_proposal, documents, folder, local_inputs, operations, snapshot
from tuldok_project.errors import AdditionalBuildsRequired, ProjectError

REPO = Path(__file__).resolve().parents[1]
NOTE, COMMIT = 'b' * 40, 'a' * 40
TARGET = 'steps/recheck'
DIGEST = 'c' * 64
BLOB = 'd' * 40
ARGS = {'name': 'review', 'revision': NOTE}


def function(proposal, planner, builds, source_git, resolve):
    """Run the actual method body on injected collaborators without importing psycopg."""
    file = REPO / 'tuldok_project/service.py'
    parse = ast.parse(file.read_text())
    service = next(n for n in parse.body if isinstance(n, ast.ClassDef) and n.name == 'Service')
    method = next(n for n in service.body if isinstance(n, ast.FunctionDef) and n.name == '_decision_proposal_plan')
    # Only the relative import is injected; all service decision logic is exact source.
    method.body = [stmt for stmt in method.body if not isinstance(stmt, ast.ImportFrom)]
    scope = dict(decision_proposal=proposal, local_inputs=local_inputs, plan=planner, builds=builds, snapshot=source_git,
                 AdditionalBuildsRequired=AdditionalBuildsRequired,
                 documents=documents, folder=folder, os=SimpleNamespace(path=SimpleNamespace(
                     join=os_path.join, normpath=os_path.normpath, relpath=os_path.relpath, realpath=resolve)),
                 store=SimpleNamespace(ProjectError=ProjectError))
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(file), 'exec'), scope)
    return scope[method.name]


class Plan(dict):
    pass


class ProposalPlanSurface(unittest.TestCase):
    def setUp(self):
        self.project_id = '1' * 32
        self.manifest = {'id': self.project_id, 'code_root': '../code'}
        self.state = {'folder': '/repo/project', 'project': self.manifest, 'code_root': self.manifest['code_root']}
        self.project = SimpleNamespace(project_id=self.project_id, _state=Mock(return_value=self.state))
        self.service = SimpleNamespace(folder='/repo/project', _open=Mock(return_value=nullcontext(self.project)),
                                       project_id=self.project.project_id)
        pin = {'blob': BLOB, 'sha256': DIGEST, 'repository_path': 'project/steps/recheck.json'}
        self.checked = {'proposal': {'project': {'path': 'project', 'id': self.project_id},
                                     'target': {'reference': TARGET, 'definition': pin},
                                     'rule': {'repository_path': 'project/notes/rule.json'},
                                     'evidence': [{'repository_path': 'project/notes/check.json'}],
                                     'inputs': [{'repository_path': 'data/cases.csv'}]},
                        'prepared_target': {'state': 'ready-for-preview', 'reason': None, 'reference': TARGET,
                                            'revision': COMMIT, 'definition_blob': BLOB, 'definition_sha256': DIGEST},
                        'proposal_source': {'revision': NOTE, 'blob': BLOB}}
        self.proposal = SimpleNamespace(Refused=type('Refused', (Exception,), {}),
                                        _reopen_for_plan=Mock(return_value=self.checked), _pins=decision_proposal._pins)
        self.head = SimpleNamespace(commit=COMMIT, top='/repo', prefix='project',
                                    _local=lambda name: 'project/' + name,
                                    required=Mock(side_effect=lambda *_: iter([json.dumps(self.manifest)])))
        self.source = SimpleNamespace(commit=COMMIT, top='/repo', prefix='code')
        self.resolve = Mock(return_value='/repo/code')
        self.tree = SimpleNamespace(realpath=Mock(return_value='/repo/code'), isdir=Mock(return_value=True))
        self.git = SimpleNamespace(ProjectDocuments=Mock(side_effect=lambda directory:
                                   self.head if directory == self.service.folder else self.source),
                                   _changed_tracked=Mock(return_value=[]), CommitFiles=Mock(return_value=self.tree),
                                   SnapshotError=snapshot.SnapshotError)
        self.finish = Mock()
        self.builds = SimpleNamespace(_code_root=Mock(return_value='/repo/code'),
                                      Inspection=Mock(return_value=SimpleNamespace(verify_definitions=self.finish)))
        self.made = Plan(targets=[TARGET], buildable=True, notes=['/secret/data'], review='approval-identifier',
                         counts={'build': 1, 'set-up': 0, 'blocked': 0, 'ready': 0, 'built': 1},
                         steps=[{'action': 'built', 'reference':'steps/source', 'scratch': True, 'command': ['/secret/script']}])
        for cost in ('gpu_steps', 'disk_gb', 'disk_unknown', 'wall_hours', 'wall_unknown', 'estimated_disk_gb',
                     'estimated_disk_steps', 'estimated_wall_hours', 'estimated_wall_steps'):
            self.made[cost] = 0
        self.made.review = {'commit': COMMIT, 'definitions': {TARGET: DIGEST}, 'targets':[TARGET], 'scratch':False,
                            'steps':[{'reference': TARGET}], 'products':{'steps/source':'e' * 32}}
        self.planner = SimpleNamespace(review=Mock(return_value=self.made))
        self.read = function(self.proposal, self.planner, self.builds, self.git, self.resolve)

    def call(self):
        return self.read(self.service, ARGS, {'kind':'agent','scopes':['inspect']})

    def test_only_exact_closed_inspect_selector(self):
        op = operations.by_name('decision_proposal_plan')
        self.assertEqual((op.who, op.mutation), ('inspect', False))
        jsonschema.validate(ARGS, op.arguments)
        for field in ('target', 'compare_to', 'input_check', 'review', 'path', 'execution'):
            with self.subTest(field=field), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate({**ARGS, field:'mistake'}, op.arguments)

    def test_existing_planner_and_safe_projection(self):
        result = self.call()
        self.proposal._reopen_for_plan.assert_called_once_with('/repo/project', 'review.json', revision=NOTE,
                                                               compare_to=COMMIT, expected_project=self.service.project_id)
        self.planner.review.assert_called_once_with(self.project, [TARGET], targets_only=True)
        self.finish.assert_called_once_with(COMMIT, {TARGET:DIGEST})
        self.git.CommitFiles.assert_called_once_with('/repo', COMMIT, None)
        self.tree.realpath.assert_called_once_with('/repo/project/../code')
        self.assertEqual(self.resolve.call_count, 3)
        self.assertEqual(result['target'], TARGET)
        self.assertEqual(set(result), set(operations.by_name('decision_proposal_plan').result))
        self.assertEqual(result['steps'][0], {'reference':'steps/source','action':'built','reused_run':'e'*32,'exploratory':True})
        self.assertNotIn('approval-identifier', str(result))
        self.assertNotIn('/secret/', str(result))
        self.assertGreaterEqual(self.git._changed_tracked.call_count, 3)
        self.assertEqual(self.git._changed_tracked.call_args.args[1], [
            'data/cases.csv', 'project/notes/check.json', 'project/notes/rule.json', 'project/steps/recheck.json',
            'project/tuldok.json',
        ])

    def test_shared_revision_plan_reuses_only_immutable_proof(self):
        from test_decision_proposal import DecisionProposalTests

        fixture = DecisionProposalTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.target_fixture()
        note = fixture.saved()
        target = fixture.proposal['target']['reference']
        definition = fixture.proposal['target']['definition']
        state = {'folder': str(fixture.project), 'project': fixture.manifest,
                 'code_root': fixture.manifest['code_root']}
        project = SimpleNamespace(project_id=fixture.id, _state=lambda: state)
        host = SimpleNamespace(folder=str(fixture.project), project_id=fixture.id,
                               _open=Mock(return_value=nullcontext(project)))

        # Keep real Git reads in each guard; the configured store and plan remain inert.
        def verify(commit, hashes):
            self.assertEqual(hashes, {target: definition['sha256']})
            limits = {folder.PROJECT_FILE: folder.PROJECT_LIMIT, target + '.json': folder.DEFINITION_LIMIT}
            manifest, step = snapshot.files_at(fixture.project, commit, limits)
            self.assertEqual(documents.decode(manifest[1]), project._state()['project'])
            self.assertEqual(sha256(step[1]).hexdigest(), hashes[target])

        verification = Mock(side_effect=verify)
        builds = SimpleNamespace(_code_root=lambda *_a, **_k: str(fixture.repo),
                                 Inspection=lambda _project: SimpleNamespace(verify_definitions=verification))
        planner = SimpleNamespace(review=Mock())
        run = function(decision_proposal, planner, builds, snapshot, os_path.realpath)

        # Second variant advances HEAD, retaining the original proposal and all selected bytes.
        for distinct in (False, True):
            if distinct:
                fixture.write('notes/other.md', 'Unrelated edit committed after the proposal')
                head = fixture.commit('Advance HEAD without changing selected inputs')
            else:
                head = note
            made = Plan(self.made, targets=[target], steps=[{'reference': target, 'action': 'build'}])
            made.review = {'commit': head, 'definitions': {target: definition['sha256']},
                           'targets': [target], 'scratch': False, 'steps': [{'reference': target}], 'products': {}}
            planner.review.return_value = made
            responses, traces = [], []
            legacy = SimpleNamespace(Refused=decision_proposal.Refused, _pins=decision_proposal._pins,
                                     _reopen_for_plan=decision_proposal.reopen)
            for proposal_reader in (legacy, decision_proposal):
                method = (function(proposal_reader, planner, builds, snapshot, os_path.realpath)
                          if proposal_reader is legacy else run)
                with patch.object(snapshot, '_git', wraps=snapshot._git) as calls:
                    checked = method(host, {'name': 'proposal', 'revision': note},
                                     {'kind': 'agent', 'scopes': ['inspect']})
                responses.append(checked)
                traces.append([call.args for call in calls.call_args_list])
            self.assertEqual(responses[0], responses[1])
            self.assertEqual(responses[1]['planning_revision'], head)
            self.assertNotIn('review', responses[1])
            live = [[args for args in trace if args[2] == 'status' or 'HEAD^{commit}' in args]
                    for trace in traces]
            self.assertEqual(live[0], live[1])
            self.assertEqual(sum(args[2] == 'status' for args in live[1]), 5)
            self.assertEqual(len(live[1]), 11)
            if distinct:
                self.assertEqual(len(traces[1]), len(traces[0]))
            else:
                self.assertLessEqual(len(traces[1]) * 100, len(traces[0]) * 95)
        self.assertEqual(verification.call_count, 4)
        self.assertEqual(fixture.git('status', '--porcelain'), '')

    def test_exact_blocked_target_explains_only_required_private_inputs(self):
        step = {'action': 'build', 'reference': TARGET, 'command': ['python', '/secret/entry.py']}
        self.made['steps'] = [step]
        self.made['counts'] = dict.fromkeys(self.made['counts'], 0) | {'build': 1}
        self.made.input_bindings = local_inputs.bindings(self.made['steps'])
        unblocked = self.call()

        self.made['request_problem'] = 'Unchecked internal detail: /secret/private-profile.'
        generic = self.call()
        self.assertEqual(generic, {**unblocked, 'state': 'blocked'})
        self.assertNotIn('pinned private input', generic['notice'])

        step['local_inputs'] = {'PRIVATE_SOURCE': 'file:' + 'f' * 64}
        self.made.input_bindings = local_inputs.bindings(self.made['steps'])
        blocked = self.call()
        self.assertEqual({**blocked, 'notice': generic['notice']}, generic)
        self.assertIn('Review this target’s pinned private input', blocked['notice'])
        self.assertIn('authorized machine', blocked['notice'])
        self.assertIn('does not verify the input contents', blocked['notice'])
        self.assertIn('approve any execution separately', blocked['notice'])
        for secret in ('/secret/', 'PRIVATE_SOURCE', 'file:', 'approval-identifier'):
            self.assertNotIn(secret, json.dumps(blocked))

        step['action'] = 'built'
        self.made['counts'].update(build=0, built=1)
        self.assertEqual(self.call()['notice'], generic['notice'])

    def test_extra_build_guard_explains_a_separate_review_without_exporting_dependencies(self):
        path = REPO / 'tuldok_project/plan.py'
        tree = ast.parse(path.read_text())
        guard = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'require_targets_only')
        scope = dict(AdditionalBuildsRequired=AdditionalBuildsRequired, ProjectError=ProjectError)
        exec(compile(ast.Module(body=[guard], type_ignores=[]), str(path), 'exec'), scope)
        guard = scope['require_targets_only']
        dependency = 'steps/private-preparation'
        coverage = {'every': False, 'steps': [{'reference': dependency}, {'reference': TARGET}]}
        with self.assertRaises(AdditionalBuildsRequired) as direct:
            guard(coverage, [TARGET])
        self.assertIsInstance(direct.exception, ProjectError)
        self.assertEqual((direct.exception.code, direct.exception.references), ('blocked', [dependency]))
        self.assertEqual(str(direct.exception), f'Additional builds required: {dependency}. '
                        'Use a profile with those products ready or review a wider plan separately.')
        with self.assertRaises(ProjectError) as retry:
            guard(coverage, [TARGET], request_id='a' * 32)
        self.assertNotIsInstance(retry.exception, AdditionalBuildsRequired)
        self.assertEqual(retry.exception.code, 'conflict')

        self.planner.review.side_effect = direct.exception
        with self.assertRaises(ProjectError) as proposal:
            self.call()
        public = proposal.exception
        self.assertEqual((public.code, public.references, public.problems, public.files), ('blocked', [], [], []))
        self.assertEqual(str(public), 'This target needs additional builds. Review a wider ordinary plan separately '
                         'before deciding whether to request work.')
        self.finish.assert_not_called()

        self.planner.review.side_effect = ProjectError('/secret/generic', 'blocked', references=[dependency])
        with self.assertRaises(ProjectError) as generic:
            self.call()
        self.assertEqual((generic.exception.code, generic.exception.references), ('blocked', []))
        self.assertEqual(str(generic.exception), 'Proposal plan unavailable. Check the committed proposal and current project.')

    def test_failed_guard_never_calls_planner(self):
        self.checked['prepared_target'].update(state='blocked', reason='selected-files-changed')
        with self.assertRaises(ProjectError) as denied:
            self.call()
        self.assertEqual(denied.exception.code, 'selected-files-changed')
        self.service._open.assert_not_called()
        self.planner.review.assert_not_called()

    def test_dirty_selected_input_never_calls_planner(self):
        self.git._changed_tracked.return_value = ['data/cases.csv']
        with self.assertRaises(ProjectError) as denied:
            self.call()
        self.assertEqual(denied.exception.code, 'dirty')
        self.planner.review.assert_not_called()

    def test_explicit_comparison_report_is_selected_before_and_after_planning(self):
        path = 'project/notes/prior.json'
        self.checked['proposal']['comparison_report'] = {'repository_path': path}
        self.checked['original'] = {'state': 'checked', 'comparison_report': {'state': 'checked'}}
        for dirty_check in (1, 4):
            with self.subTest(dirty_check=dirty_check):
                self.git._changed_tracked.reset_mock()
                self.planner.review.reset_mock()
                self.finish.reset_mock()

                def changed(_root, paths):
                    self.assertIn(path, paths)
                    return [path] if self.git._changed_tracked.call_count == dirty_check else []

                self.git._changed_tracked.side_effect = changed
                with self.assertRaises(ProjectError) as denied:
                    self.call()
                self.assertEqual(denied.exception.code, 'dirty')
                self.assertNotIn(path, str(denied.exception))
                self.assertEqual(self.git._changed_tracked.call_count, dirty_check)
                self.assertEqual(self.planner.review.call_count, int(dirty_check == 4))
                self.assertEqual(self.finish.call_count, int(dirty_check == 4))

    def test_configured_project_must_match(self):
        self.project.project_id = '2' * 32
        with self.assertRaises(ProjectError) as denied:
            self.call()
        self.assertEqual(denied.exception.code, 'stale')
        self.planner.review.assert_not_called()

    def test_stale_coverage_refuses_changed_definition_or_git(self):
        for key, value in [('commit', NOTE), ('definitions', {TARGET:'0'*64}), ('targets', ['steps/other']),
                           ('scratch', True), ('steps', [{'reference':'steps/other'}])]:
            with self.subTest(key=key):
                old = self.made.review[key]; self.made.review[key] = value
                try:
                    with self.assertRaises(ProjectError) as denied:
                        self.call()
                    self.assertEqual(denied.exception.code, 'stale')
                finally:
                    self.made.review[key] = old
        self.finish.assert_not_called()

    def test_dirty_at_end_refuses_already_read_plan(self):
        self.git._changed_tracked.side_effect = [[], [], [], ['data/cases.csv']]
        with self.assertRaises(ProjectError) as denied:
            self.call()
        self.assertEqual(denied.exception.code, 'dirty')
        self.finish.assert_called_once()

    def test_fresh_preview_requires_the_committed_source_location(self):
        self.made['steps'] = [{'reference': TARGET, 'action': 'build'}]
        self.made.review['products'] = {}
        self.source.prefix = 'other'
        with self.assertRaises(ProjectError) as denied:
            self.call()
        self.assertEqual(denied.exception.code, 'stale')
        self.service._open.assert_not_called()
        self.planner.review.assert_not_called()

    def test_dirty_route_before_open_or_after_review_is_refused(self):
        for routes, planner_calls in [(['/repo/alternate'], 0),
                                      (['/repo/code', '/repo/code', '/repo/alternate'], 1)]:
            with self.subTest(planner_calls=planner_calls):
                self.resolve.side_effect = routes
                self.planner.review.reset_mock()
                self.service._open.reset_mock()
                with self.assertRaises(ProjectError) as denied:
                    self.call()
                self.assertEqual(denied.exception.code, 'dirty')
                self.assertEqual(self.planner.review.call_count, planner_calls)
                self.assertEqual(self.service._open.call_count, planner_calls)

    def test_store_errors_preserve_only_code_not_machine_details(self):
        self.service._open.side_effect = ProjectError('/secret/checkout', 'bound-elsewhere',
                                                     files=['/secret/code'], problems=['/secret/detail'])
        with self.assertRaises(ProjectError) as denied:
            self.call()
        self.assertEqual(denied.exception.code, 'bound-elsewhere')
        self.assertNotIn('/secret/', str(denied.exception))
        self.assertEqual((denied.exception.files, denied.exception.problems), ([], []))
        self.planner.review.assert_not_called()

    def test_blocked_visible_no_authority(self):
        self.made['counts']['set-up'] = 1
        self.assertEqual(self.call()['state'], 'blocked')
