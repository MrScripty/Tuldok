"""The operations table and the service of a served project folder (spec-m7.md, sections 2, 3 and 5).

The table is tested as data. Everything else needs a database and runs only
when TULDOK_DATABASE_URL names a disposable cluster. The service tests start
from test_tuldok_project_builds.BuildCase (a Git-committed copy of the
buildable fixture with its environment connected, dropped afterwards); the
results tests from test_tuldok_project_store.StoreCase (a copy of the
minimal fixture). Every result is passed through json.dumps(allow_nan=False).
The builds run the fixture's stand-in scripts; no GPU is used.
"""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import jsonschema
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from metadata import connection_info  # noqa: E402
from tuldok_project import operations  # noqa: E402
from tuldok_project.service import Service  # noqa: E402
from tuldok_project.store import ProjectError  # noqa: E402
import test_tuldok_project_builds as builds_base  # noqa: E402
import test_tuldok_project_store as store_base  # noqa: E402

ALL_SCOPES = ['admin', 'approve-execution', 'approve-review', 'cancel', 'edit', 'execute', 'expose-holdout',
              'freeze', 'inspect']
OWNER = {'actor_id': 'owner-1', 'kind': 'owner', 'label': 'The owner', 'scopes': ALL_SCOPES}


def agent(*scopes):
    return {'actor_id': f'agent-{"-".join(scopes) or "none"}', 'kind': 'agent', 'label': 'An agent',
            'scopes': list(scopes)}


EVERY_AGENT_SCOPE = agent('inspect', 'edit', 'execute', 'cancel', 'freeze', 'expose-holdout')
REQUEST_OPERATIONS = ('request_build', 'approve_build', 'decline_build', 'cancel_build', 'build_requests',
                      'build_request', 'build_request_status', 'wait_build')
SECRET = 'not-to-be-sent-7f3a'


class Table(unittest.TestCase):
    """operations.OPERATIONS as data."""

    def test_every_operation_is_declared_once(self):
        names = [operation.name for operation in operations.OPERATIONS]
        self.assertEqual(len(names), 125)
        self.assertEqual(operations.by_name('matching_cases').who, 'inspect')
        self.assertIs(operations.by_name('matching_cases').mutation, False)
        proposal_plan = operations.by_name('decision_proposal_plan')
        self.assertEqual(proposal_plan.who, 'inspect')
        self.assertIs(proposal_plan.mutation, False)
        proposal = operations.by_name('decision_review_proposal')
        self.assertEqual(proposal.who, 'inspect')
        self.assertIs(proposal.mutation, False)
        review = operations.by_name('decision_review')
        self.assertEqual(review.who, 'inspect')
        self.assertIs(review.mutation, False)
        self.assertEqual(operations.by_name('check_trials').who, 'inspect')
        self.assertEqual(operations.by_name('inspect_cases').who, 'inspect')
        self.assertEqual(operations.by_name('assess').who, 'inspect')
        self.assertEqual(operations.by_name('benchmark_evidence').who, 'inspect')
        self.assertEqual(len(set(names)), len(names))
        for name in REQUEST_OPERATIONS:
            self.assertIsNotNone(operations.by_name(name))
        self.assertIsNone(operations.by_name('nothing'))
        self.assertIs(operations.by_name('summary'), operations.OPERATIONS[0])

    def test_every_schema_is_closed_and_valid(self):
        for operation in operations.OPERATIONS:
            with self.subTest(operation.name):
                jsonschema.Draft202012Validator.check_schema(operation.arguments)
                self.assertEqual(operation.arguments['type'], 'object')
                self.assertIs(operation.arguments['additionalProperties'], False)
                self.assertTrue(set(operation.arguments['required']) <= set(operation.arguments['properties']))

    def test_every_row_has_a_summary_sentence_a_rule_and_result_keys(self):
        for operation in operations.OPERATIONS:
            with self.subTest(operation.name):
                summary = operation.summary
                self.assertTrue(summary[0].isupper() and summary.endswith('.'), summary)
                self.assertNotIn('. ', summary[:-1])
                self.assertIn(operation.who, operations.WHO)
                self.assertIsInstance(operation.mutation, bool)
                self.assertTrue(operation.result)
                self.assertEqual(len(set(operation.result)), len(operation.result))

    def test_mutations_and_owner_rows(self):
        mutations = {operation.name for operation in operations.OPERATIONS if operation.mutation}
        self.assertEqual(mutations, {'keep_matrix', 'keep_case_variant', 'keep_benchmark_variant', 'draft_script',
                                     'set_definition', 'remove_definition', 'revert_definition', 'save', 'resolve_conflict',
                                     'import_values', 'check_environment', 'connect_environment',
                                     'disconnect_environment', 'request_build', 'approve_build', 'decline_build',
                                     'cancel_build', 'cancel_run', 'request_checkpoint_stop', 'stop_run', 'set_annotation', 'revert_annotations',
                                     'set_endpoint', 'set_embedder', 'keep_annotation',
                                     'serve_start', 'serve_approve', 'serve_stop', 'serve_values'})
        owner = {operation.name for operation in operations.OPERATIONS if operation.who == 'owner'}
        self.assertEqual(owner, {'connect_environment', 'disconnect_environment', 'approve_build', 'decline_build',
                                 'set_endpoint', 'find_endpoints', 'experiment_notes', 'set_embedder', 'serve_approve'})

    def test_error_status(self):
        self.assertEqual([operations.error_status(code) for code in
                          ('not-found', 'invalid', 'forbidden', 'conflict', 'unavailable', 'stale')],
                         [404, 400, 403, 409, 409, 409])


def plain(test, result):
    """The result as JSON text; fails the test when it is not plain JSON."""
    test.assertIsInstance(result, dict)
    return json.dumps(result, allow_nan=False)


class ServiceCase(builds_base.BuildCase):
    """BuildCase with a Service for the copy."""

    def setUp(self):
        super().setUp()
        self.service = Service(self.folder)
        self.service.start()
        self.addCleanup(self.service.close)

    def call(self, name, arguments=None, actor=OWNER):
        result = self.service.call(name, arguments or {}, actor)
        plain(self, result)
        return result

    def refused(self, name, arguments=None, actor=OWNER):
        with self.assertRaises(ProjectError) as caught:
            self.service.call(name, arguments or {}, actor)
        return caught.exception

    def activity(self):
        return self.call('activity', {'limit': 500})['items']


class WhoRules(ServiceCase):

    def test_inspect(self):
        self.assertEqual(self.call('summary', actor=agent('inspect'))['worker'], 'running')
        unstarted = Service(self.folder)
        self.addCleanup(unstarted.close)
        self.assertEqual(unstarted.call('summary', {}, OWNER)['worker'], 'stopped')  # before start()
        self.call('summary', actor=OWNER)
        self.assertEqual(self.refused('summary', actor=agent()).code, 'forbidden')
        self.assertEqual(self.refused('summary', actor=agent('edit', 'cancel')).code, 'forbidden')
        self.assertEqual(self.refused('summary', actor={**OWNER, 'scopes': ['edit']}).code, 'forbidden')

    def test_edit(self):
        self.assertEqual(self.refused('save', actor=agent('inspect', 'cancel', 'execute')).code, 'forbidden')
        self.call('save', actor=agent('edit'))
        self.call('save', actor=OWNER)

    def test_cancel(self):
        self.assertEqual(self.refused('cancel_run', {'run': 'abcdef12'}, actor=agent('inspect', 'edit')).code,
                         'forbidden')
        # Past the actor check, the run is looked for.
        self.assertEqual(self.refused('cancel_run', {'run': 'abcdef12'}, actor=agent('cancel')).code, 'not-found')
        self.assertEqual(self.refused('cancel_run', {'run': 'abcdef12'}, actor=OWNER).code, 'not-found')

    def test_request(self):
        arguments = {'targets': ['benchmarks/score']}
        self.assertEqual(self.refused('request_build', arguments, actor=agent('inspect', 'edit', 'cancel')).code,
                         'forbidden')
        self.assertEqual(self.refused('request_build', arguments, actor=agent('execute')).code, 'forbidden')
        # Past the actor check, the request is made (an agent's waits) or refused for what it asks.
        self.assertEqual(self.call('request_build', arguments, actor=agent('inspect', 'execute'))['state'],
                         'awaiting-approval')
        self.assertEqual(self.refused('request_build', {'targets': []}, actor=OWNER).code, 'nothing-to-build')

    def test_owner(self):
        arguments = {'reference': 'environments/test-python', 'interpreter': sys.executable}
        self.assertEqual(self.refused('connect_environment', arguments, actor=EVERY_AGENT_SCOPE).code, 'forbidden')
        self.assertEqual(self.refused('approve_build', {'request': 'abcdef12'}, actor=EVERY_AGENT_SCOPE).code,
                         'forbidden')
        self.assertEqual(self.refused('connect_environment', arguments,
                                      actor={**OWNER, 'scopes': ['inspect', 'edit']}).code, 'forbidden')
        self.assertTrue(self.call('connect_environment', arguments)['ok'])
        self.assertEqual(self.refused('approve_build', {'request': 'abcdef12'}).code, 'not-found')

    def test_forbidden_calls_write_no_activity(self):
        self.refused('save', actor=agent('inspect'))
        self.refused('disconnect_environment', {'reference': 'environments/test-python'}, actor=EVERY_AGENT_SCOPE)
        self.assertEqual(self.activity(), [])

    def test_unknown_operation(self):
        self.assertEqual(self.refused('drop_everything').code, 'not-found')


class Arguments(ServiceCase):

    def test_invalid_arguments_are_refused_with_one_problem_per_error(self):
        refused = self.refused('results', {'benchmark': '', 'limit': 5000, 'colour': 'red'})
        self.assertEqual(refused.code, 'invalid')
        self.assertEqual(len(refused.problems), 3)
        self.assertEqual(sorted(problem.pointer for problem in refused.problems), ['/', '/benchmark', '/limit'])
        self.assertEqual(self.refused('plan', {'targets': ['x'] * 51}).code, 'invalid')
        self.assertEqual(self.refused('summary', ['not', 'an', 'object']).code, 'invalid')
        self.assertEqual(self.refused('chart', {}).code, 'invalid')

    def test_an_invalid_mutation_is_recorded(self):
        self.assertEqual(self.refused('set_definition', {'reference': 'recipes/fit-b'}).code, 'invalid')
        [row] = self.activity()
        self.assertEqual((row['operation'], row['target'], row['outcome']), ('set_definition', 'recipes/fit-b',
                                                                             'invalid'))


class Reads(ServiceCase):
    """Every read operation answers with its declared keys and plain JSON."""

    def test_every_read(self):
        from test_next_test_decision_rule import valid as decision_rule
        from tuldok_project import decision_proposal, snapshot

        notes = self.folder / 'notes'
        notes.mkdir(exist_ok=True)
        (notes / 'read-coverage-rule.json').write_text(json.dumps(decision_rule()), encoding='utf-8')
        (notes / 'read-coverage-evidence.json').write_text('{"scope":"example only"}', encoding='utf-8')
        self.commit('Commit the proposal rule.')
        basis = snapshot.ProjectDocuments(self.folder).commit
        proposal = decision_proposal.preview(
            self.folder, revision=basis, question='What should we test next?',
            rationale='The fixture records only a bounded example.',
            next_test='Review the selected evidence before attempting a new run.',
            rule='notes/read-coverage-rule.json',
            evidence=[{'scope': 'project', 'path': 'notes/read-coverage-evidence.json'}],
            inputs=[{'scope': 'project', 'path': 'steps/gpu-one.json'}], target='steps/gpu-one')
        (notes / 'read-coverage-proposal.json').write_text(json.dumps(proposal), encoding='utf-8')
        self.commit('Commit the reviewed proposal note.')
        proposal_revision = snapshot.ProjectDocuments(self.folder).commit
        self.build_all()
        run_id = self.runs('recipes/fit-a')[0]['id']
        self.assertTrue(self.build('steps/gpu-one')['ok'])
        selection = {'validation': ['steps/gpu-one']}
        receipt = self.call('evidence', selection, actor=agent('inspect'))
        arguments = {
            'output_table': {'run': run_id, 'output': 'cases'},
            'output_figure': {'run': run_id, 'output': 'plot'},
            'case_note': dict(run=run_id, output='cases', case='1', reasoning='Review', limitation='One',
                              next_experiment='Test', compare=dict(run=run_id, output='cases', key='id',
                                                                  truth='true', prediction='new', baseline='old')),
            'case_followup': dict(receipt='missing', outcome='Observed', evidence='Runs', limitation='One',
                                  next_experiment='Test'),
            'check_trials': dict(run=run_id),
            'training_budget': dict(runs=[run_id]),
            'matrix_report': dict(benchmark='study-validation', design_text='{}'),
            'matching_cases': dict(benchmark='score', subject='zero', metric='error'),
            'preview_matrix': dict(design_text='{}'),
            'case_link': dict(receipt='missing', followup=1, path='report.json'),
            'saved_case': {}, 'open_case_note': {'receipt': 'missing'},
            'draft_benchmark_variant': dict(parent='benchmarks/score', name='paired', append=['--paired']),
            'draft_case_variant': dict(receipt='missing', reference='steps/x', question='Why?', command=['python']),
            'build_request': {'request': 'abcdef12'},
            'build_request_status': {'request': 'a' * 32},
            'wait_build': {'request': 'a' * 32, 'seconds': 1},
            'evidence': selection, 'handoff': selection, 'resume': {'receipt': json.dumps(receipt)},
            'summary': {}, 'workspace_refresh': {'mode': 'sources'}, 'status': {}, 'check': {}, 'definitions': {'kind': 'recipe'},
            'definition': {'reference': 'recipes/fit-a'}, 'graph': {}, 'results_overview': {},
            'assess': {'benchmark': 'score'},
            'inspect_cases': {'benchmark': 'score', 'subject': 'fit-a', 'metric': 'error'},
            'benchmark_evidence': {'benchmark': 'score', 'result_sha256': '0' * 64},
            'results': {'benchmark': 'benchmarks/score', 'limit': 3}, 'values': {'benchmark': 'score', 'subject': 'fit-a'},
            'chart': {'chart': 'score-ranking', 'svg': True, 'theme': 'dark'}, 'report': {'theme': 'dark'},
            'plan': {'targets': ['benchmarks/score']}, 'estimates': {}, 'environments': {},
            'environment': {'reference': 'environments/test-python'}, 'runs': {'limit': 2},
            'decision_review': {'reference': 'steps/gpu-one'},
            'decision_review_proposal': {'name': 'read-coverage-proposal', 'revision': proposal_revision},
            'decision_proposal_index': {},
            'decision_proposal_plan': {'name': 'read-coverage-proposal', 'revision': proposal_revision},
            'run': {'run': run_id}, 'progress': {'run': run_id[:8]}, 'products': {}, 'activity': {},
            'map': {}, 'note': {'path': 'missing.md'}, 'recipe_results': {'recipe': 'recipes/fit-a'},
            'draft_branch': {'recipe': 'recipes/fit-a', 'title': 'Fit c'},
            'records': {'run': run_id}, 'record': {'run': run_id, 'id': 'weights.json'}, 'inside': {'run': run_id},
            'array_slice': {'run': run_id, 'path': 'weights.npy'},
            'array_summary': {'run': run_id, 'path': 'weights.npy'},
            'weights': {'run': run_id},
            'weights_compare': {'run': run_id, 'path': 'weights.json', 'other_run': run_id,
                                'other_path': 'weights.json'},
            'array_tiles': {'run': run_id, 'path': 'weights.npy'},
            'fields': {'run': run_id}, 'field_compare': {'run': run_id, 'entry': 0, 'case': 0},
            'model_graph': {'run': run_id}, 'model_graph_overlay': {'run': run_id, 'kind': 'parameters'},
            'model_graph_compare': {'run': run_id, 'other_run': run_id},
            'training': {'run': run_id}, 'training_series': {'run': run_id, 'series': [{'name': 'loss'}]},
            'training_histograms': {'run': run_id, 'name': 'w', 'kind': 'weights'},
            'training_samples': {'run': run_id}, 'training_sample': {'run': run_id, 'index': 0},
            'model_compare': {'recipes': ['recipes/fit-a', 'recipes/fit-b']}, 'benchmark_axes': {'benchmark': 'score'},
            'intervals': {'benchmark': 'benchmarks/score'},
            'served': {}, 'serve_session': {'session': 'a' * 32},
            'serve_predict': {'model': 'fit-a', 'inputs': {}},
            'annotation_tasks': {}, 'annotated_records': {'task': 'none-here'},
            'annotation': {'task': 'none-here', 'record': 'r1'},
            'annotation_sets': {'task': 'none-here'}, 'annotation_agreement': {'task': 'none-here'},
            'annotation_compare': {'task': 'none-here', 'record': 'r1', 'sets': ['kept']},
            'endpoint': {}, 'find_endpoints': {}, 'experiment_notes': {}, 'suggestion_models': {'task': 'none-here'},
            'suggest_annotation': {'task': 'none-here', 'record': 'r1', 'model': 'm'},
            'embeddings': {'dataset': 'datasets/numbers'},
            'embedding_map': {'run': run_id, 'name': 'none-here'},
            'embedding_neighbours': {'run': run_id, 'name': 'none-here', 'record': 'r1'},
            'embedding_duplicates': {'run': run_id, 'name': 'none-here'},
            'embedding_outliers': {'run': run_id, 'name': 'none-here'},
            'embedding_leakage': {'run': run_id, 'name': 'none-here'},
            'sweeps': {},
            'sweep': {'sweep': 'none-here'},
        }
        reads = [operation for operation in operations.OPERATIONS if not operation.mutation]
        arguments['build_requests'] = {'state': 'queued', 'limit': 5}
        self.assertEqual({operation.name for operation in reads}, set(arguments))
        for operation in reads:
            with self.subTest(operation.name):
                if operation.name in ('matrix_report', 'preview_matrix'):
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'invalid')
                    continue
                if operation.name == 'training_budget':
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'not-ready')
                    continue
                if operation.name in ('build_request', 'build_request_status', 'wait_build'):  # no requests here
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'not-found')
                    continue
                if operation.name in ('array_slice', 'array_summary', 'array_tiles'):  # no arrays here; tested in
                    # test_tuldok_project_inside and test_tuldok_project_weights
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'not-found')
                    continue
                if operation.name in ('model_graph_overlay', 'model_graph_compare', 'training_histograms',
                                      'training_sample'):  # fit-a has no model-graph.json (model_graph
                    # answers path null) and logged nothing; test_tuldok_project_model_graph, _training
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'not-found')
                    continue
                if operation.name in ('open_case_note', 'draft_case_variant', 'case_followup', 'case_link', 'check_trials'):
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'invalid')
                    continue
                if operation.name in ('field_compare', 'benchmark_evidence', 'output_table', 'output_figure', 'case_note'):  # no retained fields in this fixture
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'not-found')
                    continue
                if operation.name == 'weights_compare':  # fit-a's weights are JSON; test_tuldok_project_weights
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'unsupported')
                    continue
                if operation.name in ('find_endpoints', 'experiment_notes'):
                    self.assertEqual(self.refused(operation.name, {}, actor=agent('inspect')).code, 'forbidden')
                    continue
                if operation.name in ('suggestion_models', 'suggest_annotation'):  # no task here; asked in
                    # test_tuldok_project_pumas
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'not-found')
                    continue
                if operation.name in ('annotated_records', 'annotation', 'annotation_sets', 'annotation_agreement',
                                      'annotation_compare'):  # this fixture has no task; read in
                    # test_tuldok_project_annotation_rows and test_tuldok_project_annotation_agreement
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'not-found')
                    continue
                if operation.name.startswith('embedding_'):  # no embeddings here; test_tuldok_project_curation
                    self.assertEqual(self.refused(operation.name, arguments[operation.name]).code, 'not-found')
                    continue
                if operation.name in ('serve_session', 'serve_predict'):  # nothing served; test_tuldok_project_serving
                    self.assertIn(self.refused(operation.name, arguments[operation.name]).code,
                                  ('not-found', 'not-served'))
                    continue
                if operation.name == 'sweep':  # this fixture has no sweep; read in test_tuldok_project_sweeps
                    self.assertEqual(self.refused(operation.name, arguments['sweep']).code, 'not-found')
                    continue
                if operation.name == 'note':  # this fixture has no notes; read in test_tuldok_project_workspace
                    self.assertEqual(self.refused(operation.name, arguments['note']).code, 'not-found')
                    continue
                result = self.call(operation.name, arguments[operation.name], actor=agent('inspect'))
                self.assertTrue(set(operation.result) <= set(result), set(operation.result) - set(result))
                if operation.name == 'decision_review':
                    self.assertEqual(result['retained']['state'], 'recorded')
                if operation.name == 'decision_proposal_index':
                    self.assertEqual((result['state'], result['revision']), ('authored-unchecked', proposal_revision))
                    self.assertIs(result['scientific_verification'], False)
                    self.assertIn('read-coverage-proposal', {row['name'] for row in result['proposals']})
                    self.assertEqual(self.refused(operation.name, {}, actor=agent('edit')).code, 'forbidden')
                if operation.name == 'decision_review_proposal':
                    self.assertEqual((result['original']['state'], result['comparison']['state']), ('checked', 'checked'))
                    self.assertEqual(result['proposal_source']['revision'], proposal_revision)
                if operation.name == 'decision_proposal_plan':
                    self.assertEqual(result['target'], 'steps/gpu-one')
                    self.assertEqual(result['planning_revision'], proposal_revision)
                    self.assertNotIn('review', result)
                    self.assertEqual(self.refused(operation.name, arguments[operation.name], actor=agent('edit')).code,
                                     'forbidden')
                if operation.name in ('decision_review', 'decision_review_proposal'):
                    self.assertIs(result['scientific_verification'], False)
                    self.assertEqual(self.refused(operation.name, arguments[operation.name], actor=agent('edit')).code,
                                     'forbidden')
        self.assertEqual(self.activity(), [])  # reads are not recorded

    def test_experiment_notes_require_owner_and_never_open_products(self):
        from tuldok_project import v1
        name = v1.experiment(self.code, 'weighted')['name']
        (self.code / name / 'README.md').write_text('Weighting lost one case.')
        (self.folder / 'steps' / (name + '.json')).write_bytes((self.folder / 'steps/gpu-one.json').read_bytes())
        self.commit('Publish the experiment note.')
        self.assertEqual(self.refused('experiment_notes', {}, actor=EVERY_AGENT_SCOPE).code, 'forbidden')
        self.assertEqual(self.refused('experiment_notes', {'path': 'anything'}).code, 'invalid')
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as pool, self.service._lock, \
                patch.object(self.service, '_open', side_effect=AssertionError):
            result = pool.submit(self.call, 'experiment_notes', {}).result(timeout=5)
        self.assertEqual(result, v1.read_experiment_notes(self.folder))
        self.assertEqual(result['notes'][0]['text'], 'Weighting lost one case.')

    def test_only_an_owner_can_request_the_root_handoff(self):
        manifest = self.folder / 'tuldok.json'
        content = json.loads(manifest.read_text())
        manifest.write_text(json.dumps(dict(content, code_root='..')))
        (self.root / 'HANDOFF.md').write_text('Frozen comparison')
        self.commit('A shared root document.')
        args = dict(include_handoff=True)
        self.assertEqual(self.refused('saved_case', args, actor=EVERY_AGENT_SCOPE).code, 'forbidden')
        self.assertNotIn('handoff', self.call('saved_case', actor=EVERY_AGENT_SCOPE))
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as pool, self.service._lock, \
                patch.object(self.service, '_open', side_effect=AssertionError):
            result = pool.submit(self.call, 'saved_case', args).result(timeout=5)
        self.assertEqual(result['handoff']['text'], 'Frozen comparison')
        self.assertEqual(self.refused('saved_case', dict(args, note='absent.md')).code, 'invalid')

    def test_handoff_checks_only_the_selected_targets_once(self):
        from tuldok_project import builds, snapshot

        self.assertTrue(self.build('steps/gpu-one', 'steps/gpu-two')['ok'])
        selection = {'validation': ['steps/gpu-one'], 'final': ['steps/gpu-two']}
        with patch.object(builds, 'status', wraps=builds.status) as status, \
                patch.object(snapshot, '_materialize', wraps=snapshot._materialize) as archives:
            self.assertEqual(self.refused('handoff', selection, actor=agent()).code, 'forbidden')
            self.assertEqual((status.call_count, archives.call_count), (0, 0))
            note = self.call('handoff', selection, actor=agent('inspect'))
            self.assertEqual((status.call_count, archives.call_count), (1, 1))
            self.assertEqual(status.call_args.kwargs['reproduction_targets'], ['steps/gpu-one', 'steps/gpu-two'])
            preview = self.call('resume', {'receipt': note['markdown']}, actor=agent('inspect'))
            self.assertEqual((status.call_count, archives.call_count), (2, 2))
            self.assertEqual(status.call_args.kwargs['reproduction_targets'], ['steps/gpu-one'])
            self.assertEqual(preview['state'], 'matched')
            self.assertEqual(preview['coverage'], dict(validation='matched', final='omitted'))
            full = self.call('resume', {'receipt': note['markdown'], 'include_final': True}, actor=agent('inspect'))
            self.assertEqual(full['coverage'], dict(validation='matched', final='matched'))
            self.assertEqual((status.call_count, archives.call_count), (3, 3))
        self.assertEqual(len(self.runs()), 2)

    def test_opening_shares_one_status_and_next_open_observes_edits(self):
        from tuldok_project import builds

        self.build_all()
        request = {'workspace': 'overview'}
        with patch.object(builds, 'status', wraps=builds.status) as status:
            self.assertEqual(self.refused('summary', request, actor=agent()).code, 'forbidden')
            status.assert_not_called()
            opened = self.call('summary', request, actor=agent('inspect'))
            status.assert_called_once()
        self.assertEqual(opened.pop('definitions'), self.call('definitions')['definitions'])
        self.assertEqual(opened.pop('map'), self.call('map'))
        self.assertEqual(opened, self.call('summary'))
        self.edit('benchmarks/score', lambda doc: doc['subjects'][0].update(recipe='recipes/fit-b'))
        self.commit('Change the benchmark after opening')
        changed = self.call('summary', {'workspace': 'map'})
        self.assertNotIn('definitions', changed)
        self.assertEqual(changed.pop('map'), self.call('map'))
        self.assertEqual(changed, self.call('summary'))
        self.assertNotEqual(changed['states'], opened['states'])

    def test_overview_shares_the_same_definition_labels_across_views(self):
        from tuldok_project import generations, graph

        with patch.object(graph, 'states', wraps=graph.states) as states, \
                patch.object(generations, 'labelled', wraps=generations.labelled) as generations_read:
            views = self.call('workspace_refresh', dict(mode='inspect', workspace='overview'))['reads']
            states.assert_called_once()
            generations_read.assert_called_once()
        labels = {row['reference']: row['state'] for row in views['definitions']['definitions']}
        for model in views['map']['models']:
            self.assertEqual(model['state'], labels[model['reference']])

    def test_workspace_refresh_opens_once_and_only_inspects_when_due_or_changed(self):
        from tuldok_project import builds, store

        sources = ('runs', 'build_requests', 'status', 'environments')
        for name in (*sources, 'summary', 'map', 'definitions', 'workspace_refresh'):
            self.assertEqual(operations.by_name(name).who, 'inspect')
            self.assertFalse(operations.by_name(name).mutation)
        with patch.object(store, 'open_project', wraps=store.open_project) as opened:
            self.assertEqual(self.refused('workspace_refresh', {'mode': 'sources'}, actor=agent()).code, 'forbidden')
            for args in ({}, {'mode': 'activity'}, {'mode': 'inspect', 'workspace': 'map', 'known_view': 'bad'},
                         {'mode': 'sources', 'targets': []}):
                self.assertEqual(self.refused('workspace_refresh', args).code, 'invalid')
            opened.assert_not_called()

        def refresh(mode, checked, **kwargs):
            with patch.object(store, 'open_project', wraps=store.open_project) as opened, \
                    patch.object(builds, 'status', wraps=builds.status) as status:
                answer = self.call('workspace_refresh', dict(mode=mode, **kwargs), actor=agent('inspect'))
                opened.assert_called_once()
                self.assertEqual(status.call_count, int(checked))
                self.assertIs(answer['inspected'], checked)
                return answer

        first = refresh('sources', False)
        self.assertEqual(first['reads'], {name: self.call(name) for name in sources})
        watch = dict(workspace='overview', known_activity=first['activity_key'])
        with patch.object(store.Project, 'status', side_effect=AssertionError('unnecessary status')):
            self.assertEqual(refresh('activity', False, **watch)['reads'], {})
        full = refresh('inspect', True, workspace='overview')
        expected = self.call('summary', {'workspace': 'overview', 'known_view': ''})
        self.assertEqual(full['reads'], {**first['reads'], 'map': expected.pop('map'),
                                         'definitions': {'definitions': expected.pop('definitions')}, 'summary': expected})
        due = dict(workspace='overview', known_view=expected['view_key'], known_sources=first['sources_key'])
        self.assertEqual(refresh('inspect', True, **due)['reads'], {**first['reads'], 'summary': expected})
        other = Service(self.folder)
        try:
            proposal = other.call('request_build', {'targets': ['benchmarks/score']}, agent('inspect', 'execute'))
        finally:
            other.close()
        changed = refresh('activity', True, **watch)
        self.assertEqual(changed['reads']['build_requests']['requests'][0]['id'], proposal['id'])
        self.assertIn('definitions', changed['reads'])
        self.assertEqual(refresh('inspect', True, **due), changed)
        self.assertEqual(refresh('activity', False, workspace='map', known_activity=changed['activity_key'])['reads'], {})

    def test_conditional_views_recheck_external_damage_even_when_state_counts_match(self):
        from tuldok_project import builds, workspace

        refs = ['steps/gpu-one', 'steps/gpu-two']
        self.assertTrue(self.build(*refs)['ok'])
        paths = [Path(self.products(ref)[0]['directory'], 'times.json') for ref in refs]
        original = [path.read_bytes() for path in paths]
        request = {'workspace': 'overview', 'known_view': ''}
        with patch.object(builds, 'status', wraps=builds.status) as status, \
                patch.object(workspace, '_project_map', wraps=workspace._project_map) as project_map:
            self.assertEqual(self.refused('summary', request, actor=agent()).code, 'forbidden')
            self.assertEqual(self.refused('summary', {'known_view': ''}).code, 'invalid')
            self.assertEqual(self.refused('summary', dict(request, known_view='wrong')).code, 'invalid')
            status.assert_not_called()
            opened = self.call('summary', request)
            self.assertIn('map', opened)
            again = self.call('summary', dict(request, known_view=opened['view_key']))
            self.assertEqual(again, {k: v for k, v in opened.items() if k not in ('map', 'definitions')})
            self.assertEqual((status.call_count, project_map.call_count), (2, 1))
            last = opened
            for index, path in enumerate(paths):
                path.write_bytes(b'!' * len(original[index]))
                now = self.call('summary', dict(request, known_view=last['view_key']))
                self.assertNotEqual(now['view_key'], last['view_key'])
                self.assertIn('map', now)
                by_ref = {row['reference']: row['state'] for row in now['definitions']}
                self.assertEqual(by_ref[refs[index]], 'out-of-date')
                if index:
                    self.assertEqual(last['states'], now['states'])
                path.write_bytes(original[index])
                last = now
            restored = self.call('summary', dict(request, known_view=last['view_key']))
            self.assertEqual(restored, opened)
            self.assertEqual((status.call_count, project_map.call_count), (5, 4))
        self.assertEqual(len(self.runs()), 2)

    def test_study_uses_the_results_check_and_never_accepts_a_stale_decision(self):
        from tuldok_project import builds

        self.build_all()
        args = {'benchmark': 'score', 'group': '', 'limit': 1}
        request = dict(args, include_document=True)
        original = self.call('results', args)
        self.assertNotIn('document', original)
        doc = self.call('definition', {'reference': 'benchmarks/score'})['document']
        with patch.object(builds, 'status', wraps=builds.status) as status:
            self.assertEqual(self.refused('results', request, actor=agent()).code, 'forbidden')
            status.assert_not_called()
            page = self.call('results', request, actor=agent('inspect'))
            status.assert_called_once()
            self.assertTrue(status.call_args.kwargs['recover'])
        self.assertEqual(page, dict(original, document=doc))
        self.assertGreater(page['total'], len(page['rows']))
        self.edit('benchmarks/score', lambda value: value['subjects'][0].update(recipe='recipes/fit-b'))
        self.commit('Change the subject after displaying it')
        changed = self.call('results', request)
        self.assertEqual(changed['document']['subjects'][0]['recipe'], 'recipes/fit-b')
        self.assertIn('fit-a', changed['historical_subjects'])
        self.assertTrue(changed['comparison_problem'])

    def test_reassigning_a_subject_does_not_relabel_its_previous_observations(self):
        self.build_all()
        args = {'chart': 'charts/score-ranking', 'svg': True}
        self.assertIn('recipes/fit-a', str(self.call('chart', args)['data']))
        original = self.call('results', {'benchmark': 'score'})['rows']
        self.edit('benchmarks/score', lambda doc: doc['subjects'][0].update(
            recipe='recipes/fit-b', title='Replacement recipe B'))
        self.commit('Reassign fit-a to another recipe')
        self.assertFalse(self.runs('recipes/fit-b'))
        chart = self.call('chart', args)
        self.assertNotIn('recipes/fit-b', str(chart))
        self.assertNotIn('Replacement recipe B', self.call('report')['html'])
        self.assertIn('Rebuild benchmarks/score', self.call('report')['html'])
        self.assertEqual([p['subject'] for p in chart['data']['series'][0]['points']], ['zero'])
        self.assertEqual(self.call('recipe_results', {'recipe': 'fit-b'})['rows'], [])
        model = next(m for m in self.call('map')['models'] if m['reference'] == 'recipes/fit-b')
        self.assertEqual(model['benchmarks'], 0)
        self.assertIsNone(model['value'])
        history = self.call('results', {'benchmark': 'score'})
        self.assertEqual(history['rows'], original)
        self.assertEqual(history['historical_subjects'], ['fit-a'])
        self.assertFalse((self.folder / 'results/score.csv').exists())
        self.assertEqual(len(self.build_all()['steps']), 2)
        self.assertEqual(self.call('results', {'benchmark': 'score'})['historical_subjects'], [])
        self.assertIn('Replacement recipe B', self.call('report')['html'])
        self.assertTrue(self.call('recipe_results', {'recipe': 'fit-b'})['rows'])

    def test_legacy_scores_survive_without_becoming_a_new_recipes_measurements(self):
        from tuldok_project import charts, comparing, store, workspace
        self.build_all()
        self.call('save')
        self.service.close()
        path = self.folder / 'results/score.csv'
        old = ''.join(line.rsplit(',', 1)[0] + '\n' for line in path.read_text().splitlines())
        path.write_text(old)
        self.commit('Share results in the original format')
        store.drop_project(self.project_id)
        self.edit('benchmarks/score', lambda doc: doc['subjects'][0].update(
            recipe='recipes/fit-b', title='Replacement recipe B'))
        self.commit('Change recipe without measuring')
        self.assertEqual(path.read_text(), old)
        store.drop_project(self.project_id)
        with self.opened() as project:
            history = project.result_summaries('score', subject='fit-a')
            self.assertEqual([(s.row.count, s.row.producer) for s in history], [(6, ''), (6, '')])
            self.assertFalse(workspace.recipe_results(project, 'recipes/fit-b')['rows'])
            model = next(m for m in workspace.project_map(project)['models'] if m['reference'] == 'recipes/fit-b')
            self.assertEqual((model['benchmarks'], model['value']), (0, None))
            data = charts.chart_data(project, 'score-ranking')
            point = next(p for p in data['series'][0]['points'] if p['subject'] == 'fit-a')
            self.assertEqual((point['title'], point['recipe'], point['count']), ('fit-a', None, 6))
            self.assertIn('fit-a', data['unbound'])
            for page in (charts.render_report(project), charts.render_svg(data)):
                self.assertNotIn('Replacement recipe B', page)
            for operation, args in [(comparing.gather_compare, ['recipes/fit-a', 'recipes/fit-b']),
                                    (comparing.gather_axes, 'score'), (comparing.gather_intervals, 'score')]:
                with self.assertRaisesRegex(ProjectError, 'producer evidence'):
                    operation(project, args)

    def test_saved_results_retain_their_recipe_in_an_empty_recipient_store(self):
        self.build_all()
        self.call('save')
        self.commit('Share measured scores')
        self.edit('benchmarks/score', lambda doc: doc['subjects'][0].update(
            recipe='recipes/fit-b', title='Replacement recipe B'))
        self.commit('Reassign the subject without a new measurement')
        self.service.close()
        from tuldok_project import charts, store, workspace
        store.drop_project(self.project_id)
        with self.opened() as project:
            self.assertNotIn('Replacement recipe B', charts.render_report(project))
            self.assertFalse(workspace.recipe_results(project, 'recipes/fit-b')['rows'])
            history = project.result_summaries('score', subject='fit-a')
            self.assertEqual({item.row.producer for item in history}, {'recipes/fit-a'})
            self.assertIn('zero', str(charts.chart_data(project, 'score-ranking')['series']))
            self.assertEqual(project.save()['results_written'], [])

    def test_historical_results_explain_why_statistical_comparisons_are_blocked(self):
        self.build_all()
        args = {'benchmark': 'score'}
        original = self.call('results', args)
        self.assertIsNone(original['comparison_problem'])
        self.write_code('score.py', (self.code / 'score.py').read_text() + '# changed\n')
        self.commit('Change scoring')
        history = self.call('results', args)
        self.assertEqual(original['rows'], history['rows'])
        self.assertIn('Rebuild benchmarks/score', history['comparison_problem'])
        for name in ('intervals', 'benchmark_axes'):
            self.assertEqual(self.refused(name, args).code, 'stale')
        self.build_all()
        self.assertIsNone(self.call('results', args)['comparison_problem'])

    def test_shapes(self):
        self.build_all()
        results = self.call('results', {'benchmark': 'score', 'limit': 3, 'offset': 1})
        self.assertEqual(len(results['rows']), 3)
        self.assertEqual(results['total'], 4)  # two subjects, two metrics, no groups
        self.assertEqual(self.call('runs', {'limit': 2})['runs'][0]['reference'], 'benchmarks/score')
        self.assertEqual(len(self.call('runs', {'limit': 2})['runs']), 2)
        chart = self.call('chart', {'chart': 'charts/score-ranking', 'svg': True})
        self.assertTrue(chart['svg'].startswith('<svg'))
        self.assertNotIn('svg', self.call('chart', {'chart': 'score-ranking'}))
        self.assertTrue(self.call('report')['html'].startswith('<!DOCTYPE html>'))
        summary = self.call('summary')
        self.assertEqual(summary['folder'], str(self.folder))
        self.assertEqual(self.call('plan', {'targets': ['benchmarks/score']})['counts']['build'], 0)
        progress = self.call('progress', {'run': self.runs('datasets/numbers')[0]['id']})
        self.assertTrue(progress['ended'])
        self.assertEqual(set(progress['stdout']), {'text', 'offset', 'size', 'skipped'})
        later = self.call('progress', {'run': progress['run']['id'], 'stdout_offset': progress['stdout']['offset']})
        self.assertEqual(later['stdout']['text'], '')
        self.assertIsInstance(self.call('runs')['runs'][0]['queued_at'], str)
        self.assertEqual(self.refused('definition', {'reference': 'recipes/none'}).code, 'not-found')
        self.assertEqual(self.refused('chart', {'chart': 'Not A Name'}).code, 'not-found')

    def test_plan_displays_current_capacity_without_claiming_space_is_reserved(self):
        with patch('tuldok_project.local.free_bytes', return_value=None):
            self.assertIn('unknown', self.call('plan', {'targets': ['datasets/numbers']})['notes'][0])
        with patch('tuldok_project.local.free_bytes', return_value=0):
            made = self.call('plan', {'targets': ['benchmarks/score']})
            self.assertIn('0 GB free', made['notes'][0])
            runtime = next(step for step in made['steps'] if step['kind'] == 'environment')
            self.assertEqual(set(runtime['requirements']), {'python', 'device', 'packages'})

    def test_capacity_counts_each_pending_evaluation_and_preserves_approval(self):
        self.edit('benchmarks/score', lambda doc: doc['run'].update(resources=dict(disk_gb=2)))
        self.commit('Declare a limit per evaluation.')
        args = dict(targets=['benchmarks/score'])
        with patch('tuldok_project.local.free_bytes', return_value=3_000_000_000):
            low = self.call('plan', args)
        self.assertIn('4.01 GB', low['notes'][0])
        self.assertIn('2 pending evaluations', low['notes'][0])
        self.assertIn('exceeds free space by 1.01 GB', low['notes'][0])
        self.assertIn('1 build step has no disk budget or estimate', low['notes'][0])
        self.assertEqual(low['disk_gb'], 2.01)
        with patch('tuldok_project.local.free_bytes', return_value=5_000_000_000):
            high = self.call('plan', args)
        self.assertNotIn('exceeds free space', high['notes'][0])
        self.assertEqual(low['review'], high['review'])
        self.assertTrue(self.build('benchmarks/score')['ok'])
        self.assertEqual(self.call('plan', args)['counts']['build'], 0)
        self.write_code('train.py', (self.code / 'train.py').read_text() + '\n# Refit.\n')
        self.commit('Change training only.')
        with patch('tuldok_project.local.free_bytes', return_value=3_000_000_000):
            partial = self.call('plan', args)
        self.assertEqual(partial['steps'][-1]['subjects']['run'], ['fit-a'])
        self.assertIn('2 GB', partial['notes'][0])
        self.assertNotIn('exceeds free space', partial['notes'][0])

    def test_run_never_returns_variable_values(self):
        made = self.plan('datasets/numbers')
        done = builds_base.builds.execute(self.folder, made, confirm=lambda given: True,
                                          extra_env={'SERVICE_SECRET': SECRET})
        self.assertTrue(done['ok'], done)
        run_id = done['steps'][0]['run_id']
        with self.opened() as project:
            env = project._execute('SELECT env FROM {schema}.runs WHERE id = %s', (run_id,)).fetchone()[0]
        self.assertEqual(env['SERVICE_SECRET'], SECRET)
        result = self.call('run', {'run': run_id})
        self.assertNotIn('env', result)
        self.assertEqual(result['env_names'], sorted(env))
        self.assertIn('SERVICE_SECRET', result['env_names'])
        for name in ('run', 'progress', 'runs', 'products'):
            given = {} if name in ('runs', 'products') else {'run': run_id}
            self.assertNotIn(SECRET, plain(self, self.call(name, given)), name)


class Changes(ServiceCase):

    def test_changed_script_invalidates_the_displayed_plan(self):
        args = {'targets': ['datasets/numbers']}
        made = self.call('plan', args)
        self.write_code('make_data.py', 'raise Exception()')
        self.commit('Change a reviewed script')
        self.assertEqual(self.refused('request_build', dict(args, review=made['review'])).code, 'stale')
        self.assertEqual(self.runs(), [])
        updated = self.call('plan', args)
        self.assertEqual(self.call('request_build', dict(args, review=updated['review']))['state'], 'queued')

    def test_request_for_eligible_targets_records_the_exact_reviewed_set(self):
        args = {'targets': [], 'eligible': True}
        made = self.call('plan', args)
        self.assertIn('benchmarks/score', made['targets'])
        self.assertFalse(made['every'])
        self.assertEqual(self.refused('request_build', dict(args, every=True)).code, 'invalid')
        self.assertEqual(self.refused('plan', dict(args, targets=['benchmarks/score'])).code, 'invalid')
        queued = self.call('request_build', args)
        self.assertFalse(queued['every'])
        self.assertEqual(queued['targets'], made['targets'])
        self.assertEqual(queued['covers']['targets'], made['targets'])
        text = self.edited('recipes/fit-b', lambda doc: doc.update(title='Later research'))
        self.call('set_definition', {'reference': 'recipes/fit-c', 'text': text, 'create_only': True})
        self.assertIn('recipes/fit-c', self.call('plan', args)['targets'])
        self.assertNotIn('recipes/fit-c', self.call('build_request', {'request': queued['id']})['targets'])

    def edited(self, reference, change):
        document = self.call('definition', {'reference': reference})['document']
        change(document)
        return json.dumps(document, indent=2) + '\n'

    def test_create_only_does_not_overwrite_a_saved_or_new_definition(self):
        text = self.edited('recipes/fit-b', lambda document: document.update(title='Another fit'))
        args = {'reference': 'recipes/fit-c', 'text': text, 'create_only': True}
        self.assertTrue(self.call('set_definition', args)['unsaved'])
        for name in ('fit-b', 'fit-c'):
            attempted = dict(args, reference='recipes/' + name, text=text.replace('Another fit', 'Overwrite'))
            self.assertEqual(self.refused('set_definition', attempted).code, 'exists')
            self.assertNotEqual(self.call('definition', {'reference': attempted['reference']})['title'], 'Overwrite')

    def test_set_remove_and_save(self):
        text = self.edited('recipes/fit-b', lambda document: document.update(title='Fit b, edited'))
        shown = self.call('set_definition', {'reference': 'recipes/fit-b', 'text': text}, actor=agent('edit'))
        self.assertEqual((shown['title'], shown['unsaved'], shown['text']), ('Fit b, edited', True, text))
        self.assertEqual(self.call('remove_definition', {'reference': 'charts/score-ranking'}),
                         {'removed': 'charts/score-ranking'})
        status = self.call('status')
        self.assertEqual((status['unsaved'], status['removed']), (['recipes/fit-b'], ['charts/score-ranking']))
        saved = self.call('save')
        self.assertEqual((saved['written'], saved['deleted']), (['recipes/fit-b'], ['charts/score-ranking']))
        self.assertEqual((self.folder / 'recipes' / 'fit-b.json').read_text(encoding='utf-8'), text)
        self.assertFalse((self.folder / 'charts' / 'score-ranking.json').exists())

        refused = self.refused('set_definition', {'reference': 'recipes/fit-b', 'text': '{"format": 1}'})
        self.assertEqual(refused.code, 'invalid')
        self.assertTrue(refused.problems)
        self.assertEqual(self.refused('remove_definition', {'reference': 'datasets/numbers'}).code, 'in-use')

        rows = [(row['operation'], row['target'], row['outcome'], row['actor']['kind']) for row in self.activity()]
        self.assertEqual(rows, [('remove_definition', 'datasets/numbers', 'in-use', 'owner'),
                                ('set_definition', 'recipes/fit-b', 'invalid', 'owner'),
                                ('save', '', 'done', 'owner'),
                                ('remove_definition', 'charts/score-ranking', 'done', 'owner'),
                                ('set_definition', 'recipes/fit-b', 'done', 'agent')])
        items = self.activity()
        self.assertEqual(items[0]['detail'], str(self.refused_detail('datasets/numbers')))
        self.assertEqual(items[2]['detail'], '')
        self.assertEqual(set(items[0]['actor']), {'actor_id', 'kind', 'label'})
        page = self.call('activity', {'offset': 1, 'limit': 2})
        self.assertEqual((page['total'], [item['operation'] for item in page['items']]),
                         (5, ['set_definition', 'save']))

    def test_revert(self):
        before = self.call('definition', {'reference': 'recipes/fit-b'})
        text = self.edited('recipes/fit-b', lambda document: document.update(title='Fit b, edited'))
        self.call('set_definition', {'reference': 'recipes/fit-b', 'text': text})
        self.assertEqual(self.refused('revert_definition', {'reference': 'recipes/fit-b'}, actor=agent('inspect')).code,
                         'forbidden')
        self.assertEqual(self.call('revert_definition', {'reference': 'recipes/fit-b'}, actor=agent('edit')),
                         {'reference': 'recipes/fit-b', 'dropped': False})
        self.assertEqual(self.call('definition', {'reference': 'recipes/fit-b'}), before)
        self.assertEqual(self.refused('revert_definition', {'reference': 'recipes/fit-b'}).code, 'nothing-to-revert')
        self.assertEqual(self.refused('revert_definition', {'reference': 'recipes/none'}).code, 'not-found')
        draft = self.call('draft_branch', {'recipe': 'fit-a', 'title': 'Fit c'}, actor=agent('inspect'))
        self.assertEqual(draft['problems'], [])
        self.call('set_definition', {'reference': draft['reference'], 'text': draft['text']})
        self.assertEqual(self.call('revert_definition', {'reference': draft['reference']}),
                         {'reference': 'recipes/fit-c', 'dropped': True})
        rows = [(row['operation'], row['target'], row['outcome'], row['actor']['kind']) for row in self.activity()]
        self.assertEqual(rows, [('revert_definition', 'recipes/fit-c', 'done', 'owner'),
                                ('set_definition', 'recipes/fit-c', 'done', 'owner'),
                                ('revert_definition', 'recipes/none', 'not-found', 'owner'),
                                ('revert_definition', 'recipes/fit-b', 'nothing-to-revert', 'owner'),
                                ('revert_definition', 'recipes/fit-b', 'done', 'agent'),
                                ('set_definition', 'recipes/fit-b', 'done', 'owner')])

    def refused_detail(self, reference):
        return f'{reference} is used by benchmarks/score, recipes/fit-a, recipes/fit-b; change those first.'

    def test_environment_changes(self):
        reference = 'environments/test-python'
        self.assertTrue(self.call('check_environment', {'reference': reference}, actor=agent('edit', 'inspect'))['ok'])
        gone = self.call('disconnect_environment', {'reference': reference})
        self.assertEqual(gone['disconnected'], reference)
        self.assertEqual(self.call('environment', {'reference': reference})['state'], 'not-set-up')
        self.assertEqual(self.refused('check_environment', {'reference': reference}).code, 'not-set-up')
        outcomes = [(row['operation'], row['outcome']) for row in self.activity()]
        self.assertEqual(outcomes, [('check_environment', 'not-set-up'), ('disconnect_environment', 'done'),
                                    ('check_environment', 'done')])

    def test_check_answers_for_a_folder_with_errors(self):
        (self.folder / 'datasets' / 'broken.json').write_text('{"format": ', encoding='utf-8')
        found = self.call('check')
        self.assertFalse(found['ok'])
        self.assertGreaterEqual(found['errors'], 1)
        self.assertIn('datasets/broken.json', [problem['path'] for problem in found['problems']])
        self.assertEqual(set(found['problems'][0]), {'severity', 'path', 'pointer', 'message'})
        refused = self.refused('summary')
        self.assertEqual(refused.code, 'invalid')
        self.assertTrue(refused.problems)
        # A mutation refused because the folder does not open is still recorded.
        self.assertEqual(self.refused('save').code, 'invalid')
        (self.folder / 'datasets' / 'broken.json').unlink()
        [row] = self.activity()
        self.assertEqual((row['operation'], row['outcome']), ('save', 'invalid'))
        self.assertTrue(row['detail'])

    def test_resolve_conflict(self):
        text = self.edited('recipes/fit-b', lambda document: document.update(title='Kept here'))
        self.call('set_definition', {'reference': 'recipes/fit-b', 'text': text})
        path = self.folder / 'recipes' / 'fit-b.json'
        on_disk = json.loads(path.read_text(encoding='utf-8'))
        on_disk['title'] = 'Changed on disk'
        path.write_text(json.dumps(on_disk, indent=2) + '\n', encoding='utf-8')
        refused = self.refused('summary')
        self.assertEqual((refused.code, refused.references), ('conflict', ['recipes/fit-b']))
        summary = self.call('resolve_conflict', {'choice': 'discard'})
        self.assertTrue({'project_id', 'worker', 'kinds'} <= set(summary))
        self.assertEqual(self.call('definition', {'reference': 'recipes/fit-b'})['title'], 'Changed on disk')
        self.assertEqual(self.refused('resolve_conflict', {'choice': 'maybe'}).code, 'invalid')
        outcomes = [(row['operation'], row['outcome']) for row in self.activity()]
        self.assertEqual(outcomes, [('resolve_conflict', 'invalid'), ('resolve_conflict', 'done'),
                                    ('set_definition', 'done')])

    def test_checkpoint_stop_checks_registration_and_cancel_scope_and_records_the_attempt(self):
        from tuldok_project import builds

        self.build('recipes/fit-a')
        run_id = self.runs('recipes/fit-a')[0]['id']
        args = {'run': run_id}
        op = 'request_checkpoint_stop'
        self.assertEqual(self.refused(op, args, actor=agent('inspect', 'execute')).code, 'forbidden')
        self.assertEqual(self.refused(op, {'run': run_id[:8]}).code, 'invalid')
        self.assertEqual(self.refused(op, args).code, 'not-active')
        with self.opened() as project:
            row = builds.run_details(project, run_id)
        row.update(state='running', builder_alive=True)
        root = Path(row['directory'])
        ready = root / 'checkpoint-ready'
        with patch.object(builds, 'run_details', return_value=row):
            def status():
                return self.call('progress', args)['run'].get('checkpoint_stop')

            self.assertIsNone(status())
            self.assertEqual(self.refused(op, args).code, 'invalid')
            ready.write_text('x' * 32)
            self.assertIsNone(status())
            self.assertEqual(self.refused(op, args).code, 'stale')
            ready.write_text(run_id)
            self.assertEqual(status(), 'ready')
            self.assertFalse((root / 'checkpoint-request').exists())
            first = self.call(op, args, actor=agent('cancel'))
            self.assertEqual(first, dict(id=run_id, reference='recipes/fit-a', subject='', state='running',
                                         checkpoint_requested=True, already_asked=False))
            self.assertTrue(self.call(op, args)['already_asked'])
            self.assertEqual(status(), 'requested')
            self.assertFalse((root / 'cancel').exists())
            self.assertEqual([(item['target'], item['outcome']) for item in self.activity()[:2]],
                             [(run_id, 'done'), (run_id, 'done')])

    def test_cancel_and_stop_a_finished_run(self):
        self.build('datasets/numbers')
        run_id = self.runs('datasets/numbers')[0]['id']
        self.assertEqual(self.refused('cancel_run', {'run': run_id}).code, 'not-active')
        stopped = self.call('stop_run', {'run': run_id}, actor=agent('cancel'))
        self.assertEqual((stopped['id'], stopped['was'], stopped['state']), (run_id, 'succeeded', 'succeeded'))
        rows = [(row['operation'], row['target'], row['outcome']) for row in self.activity()]
        self.assertEqual(rows, [('stop_run', run_id, 'done'), ('cancel_run', run_id, 'not-active')])

    def test_refused_request_operations_are_recorded(self):
        self.refused('cancel_build', {'request': 'abcdef12'})
        self.refused('decline_build', {'request': 'abcdef12', 'reason': 'No.'})
        rows = [(row['operation'], row['target'], row['outcome']) for row in self.activity()]
        self.assertEqual(rows, [('decline_build', 'abcdef12', 'not-found'),
                                ('cancel_build', 'abcdef12', 'not-found')])


class Results(store_base.StoreCase):
    """results, values and import_values on the minimal fixture, which has a results file and values files."""

    def setUp(self):
        super().setUp()
        self.service = Service(self.folder)
        self.addCleanup(self.service.close)

    def call(self, name, arguments=None, actor=OWNER):
        result = self.service.call(name, arguments or {}, actor)
        plain(self, result)
        return result

    def test_status_and_overview_render_only_changed_benchmarks_across_openers(self):
        from tuldok_project import result_rows, results

        # Add another benchmark after the service has opened its folder.
        self.assertEqual(self.call('status')['results_unsaved'], [])
        for directory, suffix in [('benchmarks', 'json'), ('results', 'csv')]:
            source = self.folder / directory / f'rollout.{suffix}'
            source.with_name(f'control.{suffix}').write_bytes(source.read_bytes())

        def check(renders):
            project = self.open()
            try:
                expected = project.status()
                overview = project.results_overview()
                files = result_rows.file_texts(project._connection, project.schema)
                unsaved = [name for name, (text, saved) in files.items()
                           if (None if text is None else result_rows.sha256_text(text)) != saved]
            finally:
                self.close(project)
            with patch.object(results, 'write_records', wraps=results.write_records) as write:
                self.assertEqual(self.call('results_overview')['benchmarks'], overview)
                self.assertEqual(self.call('status'), expected)
                self.assertEqual(write.call_count, renders)
            self.assertEqual(unsaved, expected['results_unsaved'])
            self.assertEqual(unsaved, [row['benchmark'] for row in overview if row['differs_from_file']])
            return unsaved

        self.assertEqual(check(1), [])
        self.assertEqual(check(0), [])
        # A second opener changes one subject and then saves it. The rows
        # remain the same across save while the recorded file digest changes.
        project = self.open()
        values = json.loads((self.base / 'values' / 'rollout-stepper-k1.json').read_text())
        values['produced'] = '2026-11-11'
        project.import_values(json.dumps(values))
        self.close(project)
        self.assertEqual(check(1), ['rollout'])
        self.assertEqual(check(0), ['rollout'])
        project = self.open()
        self.assertEqual(project.save()['results_written'], ['rollout'])
        self.close(project)
        self.assertEqual(check(0), [])
        control = self.folder / 'results' / 'control.csv'
        raw = control.read_bytes()
        control.unlink()
        self.assertEqual(check(0), [])
        control.write_bytes(raw)
        self.assertEqual(check(1), [])

    def test_refresh_detects_imported_results_and_group_labels_with_equal_status(self):
        args = dict(mode='inspect', workspace='overview')
        first = self.call('workspace_refresh', args)

        def inspect(previous):
            return self.call('workspace_refresh', dict(args, known_sources=previous['sources_key'],
                                                        known_view=previous['reads']['summary']['view_key']))

        self.assertNotIn('map', inspect(first)['reads'])
        csv = self.folder / 'results/rollout.csv'
        before = csv.read_bytes()
        after = before.replace(b',0.875,', b',0.876,', 1)
        self.assertNotEqual(after, before)
        csv.write_bytes(after)
        updated = inspect(first)
        self.assertEqual(first['reads']['status'], updated['reads']['status'])
        model = next(m for m in updated['reads']['map']['models'] if m['reference'] == 'recipes/stepper-k1')
        self.assertEqual(model['value'], 0.876)
        self.assertNotIn('map', inspect(updated)['reads'])
        csv.write_bytes(before)
        restored = inspect(updated)
        self.assertEqual(restored, first)
        settings = self.folder / 'tuldok.json'
        document = json.loads(settings.read_text())
        document['groups'][0]['title'] = 'Renamed group'
        settings.write_text(json.dumps(document))
        renamed = inspect(restored)
        self.assertEqual(renamed['reads']['map']['groups'][0]['title'], 'Renamed group')
        self.assertNotIn('map', inspect(renamed)['reads'])

    def test_render_identity_includes_resolved_producers_and_exact_numbers(self):
        from tuldok_project import results

        self.assertEqual(self.call('status')['results_unsaved'], [])
        database = self.database()
        original = database.execute(f'SELECT producers FROM {self.schema}.results_files').fetchone()[0]
        # A producer is resolved outside the summary row itself.
        with patch.object(results, 'write_records', wraps=results.write_records) as write:
            for producer, changed in [('{}', True), (json.dumps(original), False)]:
                database.execute(f'UPDATE {self.schema}.results_files SET producers = %s', (producer,))
                self.assertEqual(self.call('results_overview')['benchmarks'][0]['differs_from_file'], changed)
                self.assertEqual(self.call('status')['results_unsaved'], ['rollout'] if changed else [])
            self.assertEqual(write.call_count, 2)
            for number in [0.0, -0.0, 1e-300, None]:
                database.execute(f"""UPDATE {self.schema}.result_summaries SET mean = %s
                                    WHERE subject = 'stepper-k1' AND metric = 'seconds' AND grp = ''""", (number,))
                self.assertEqual(self.call('status')['results_unsaved'], ['rollout'])
            self.assertEqual(write.call_count, 6)

    def test_missing_managed_run_does_not_inherit_the_files_producer(self):
        self.assertEqual(self.call('status')['results_unsaved'], [])
        database = self.database()
        database.execute(f"""UPDATE {self.schema}.result_summaries SET run_id = 'gone'
                             WHERE subject = 'stepper-k1'""")
        project = self.open()
        try:
            missing = project.result_summaries('rollout', subject='stepper-k1')
            self.assertTrue(missing)
            self.assertTrue(all(not row.row.producer for row in missing))
            self.assertTrue(all(row.row.producer for row in project.result_summaries('rollout', subject='stepper-k2')))
        finally:
            self.close(project)
        self.assertEqual(self.call('status')['results_unsaved'], ['rollout'])
        database.execute(f"UPDATE {self.schema}.result_summaries SET run_id = NULL WHERE run_id = 'gone'")
        self.assertEqual(self.call('status')['results_unsaved'], [])

    def test_results_values_and_import(self):
        before = self.call('results', {'benchmark': 'rollout'})
        self.assertEqual(before['total'], len(before['rows']))
        self.assertTrue(all(row['origin'] == 'file' for row in before['rows']))
        self.assertEqual(self.call('values', {'benchmark': 'rollout', 'subject': 'stepper-k1'}),
                         {'rows': [], 'total': 0})
        text = (self.base / 'values' / 'rollout-stepper-k1.json').read_text(encoding='utf-8')
        imported = self.call('import_values', {'text': text}, actor=agent('edit'))
        self.assertEqual((imported['benchmark'], imported['subject']), ('rollout', 'stepper-k1'))
        values = self.call('values', {'benchmark': 'benchmarks/rollout', 'subject': 'stepper-k1', 'limit': 2})
        self.assertEqual((len(values['rows']), values['total']), (2, imported['values']))
        grouped = self.call('results', {'benchmark': 'rollout', 'subject': 'stepper-k1', 'group': ''})
        self.assertTrue(grouped['rows'] and all(row['group'] == '' for row in grouped['rows']))
        overview = self.call('results_overview')['benchmarks']
        self.assertEqual(overview[0]['subjects_with_values'], 1)
        with self.assertRaises(ProjectError) as caught:
            self.service.call('import_values', {'text': '{}'}, OWNER)
        self.assertEqual(caught.exception.code, 'invalid')
        items = self.call('activity')['items']
        self.assertEqual([(row['operation'], row['outcome']) for row in items],
                         [('import_values', 'invalid'), ('import_values', 'done')])


class ActivityTable(store_base.StoreCase):

    def test_an_older_schema_gets_the_table(self):
        self.close(self.open())
        with psycopg.connect(connection_info(), autocommit=True) as connection:
            connection.execute(f'DROP TABLE {self.schema}.activity')
        self.close(self.open())
        with psycopg.connect(connection_info(), autocommit=True) as connection:
            found = connection.execute("SELECT 1 FROM pg_tables WHERE schemaname = %s AND tablename = 'activity'",
                                       (self.schema,)).fetchone()
        self.assertIsNotNone(found)


if __name__ == '__main__':
    unittest.main()
