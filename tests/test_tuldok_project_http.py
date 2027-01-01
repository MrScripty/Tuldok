"""A project folder served by the app (spec-m7.md, sections 6 and 7): contracts, the HTTP routes, the clients, the page.

The contract tests need no database. Everything else needs one and runs only
when TULDOK_DATABASE_URL names a disposable cluster: each test starts from
test_tuldok_project_builds.BuildCase (a Git-committed copy of the buildable
fixture with its environment connected, dropped afterwards), opens a catalog
in the same temporary directory with a ProjectHost on that copy, and serves it
with app.make_handler on port 0. The owner signs in as the app's tests do
(auth_helpers.ExplicitOwnerFixture) and issues agent credentials. Builds run
the fixture's stand-in scripts; no GPU is used.
"""
from contextlib import nullcontext
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import agent_api  # noqa: E402
from tuldok_project import operations  # noqa: E402
import test_tuldok_project_builds as builds_base  # noqa: E402
from test_tuldok_project_cli import run as cli  # noqa: E402

REPOSITORY = Path(__file__).resolve().parents[1]
# The catalog's manifest lost five entries when the old project mode was deleted (spec-m8.md, section 10): the
# project_transfer operations, which it listed as unavailable. This is the digest of the manifest published before
# (115 operations, b31b7a2b...) with those five entries taken out; every other entry is byte for byte what it was.
PUBLISHED = {
    'catalog': (110, 'ad5cc7ac91646b39b7a20b9dfca5ec79ed96ded4b5e36732fcf1145f1cc24460'),
}
OLD_MODE = ('project_files.', 'project_transfer.')
DISCOVERY = '9c02284ed750bce31c53100d4657deaf40b519c9d17d5e3165b6b6342930b660'
PROJECT_NAMES = {'project.' + operation.name for operation in operations.OPERATIONS}
# Exported separately from the project registry at da1b94b2.
RESEARCH_V1 = {
    # Captured at ce53caa1 before opt-in checkpoint checks.
    'run': 'b696d027ab69c88da95fb3c3d3749ce03432e490857d0e2d4870303b9ed8701e',
    # Original per-case intervals before the fit comparison at 1375e0eb.
    'intervals': 'da19a4565c764881644a285df1984825fb50116147ada945f2b4e27422e8dc16',
    # Exported at 6b25742b before workspace capture.
    'draft_script': 'a1d687210d848b989b9d8c47831e4100842187c9473e395a1cba95875efbd475',
    # Captured at c678081e before opt-in study discovery.
    'summary': '8df25eb20d38ae8794ae1f2034ea7688c75bf3c4fe6df5a9897787c9e81c2d28',
    # Unchanged through 7a2eec50, before full-panel ordering in the workspace.
    'inspect_cases': 'bade130be09b30f348da0fee5d4ae9eaa1c23856e9f42ab3120ba7e405ed9cd2',
    'embedding_leakage': '1d4ad293e17dad51878e2cc5abef953c16147c8942a2a6fdb1e61c389bab31c9',
    'plan': 'f0c6fc11e5b62761d9f29b94f517766ece85fa2b54150b45aab899ea8a76302a',
    'request_build': 'e9a8bf13938f936f873c764d98f533efd89b34c6ad1de95dc93526481c079406',
    # Captured at b18516ed before concise study checks.
    'saved_case': '961e8eff50a8abbcd9f22fcc3c1b5dc40271f2d167a568bec32b4ed97ae0479e',
    'training': 'a1c03512c36711c94f0b58ffa01090a662e4816dc6a66c0d0584ce9064919150',
    'weights_compare': '9c0ed713efa508a2035e51378e922c20c5068c674b61964d241b48b4c70200f3',
}
AGENT_SCOPES = ['inspect', 'edit', 'execute', 'cancel']
# The files of the project workspace page and their media types (app.py serves each with '; charset=utf-8').
DECISION_FILES = {
    '/project-workspace/decision-review.css': 'text/css',
    '/project-workspace/decision-review.js': 'text/javascript',
    '/project-workspace/decision-proposal.js': 'text/javascript',
}
DECISION_UNLISTED = ('/static/project-workspace/decision-review.js', '/project-workspace/decision-review',
                     '/project-workspace/decision-proposal.css', '/project-workspace/unlisted-decision.js')
WORKSPACE_FILES = {
    **DECISION_FILES,
    '/project-workspace/base.css': 'text/css',
    '/project-workspace/adapter.js': 'text/javascript',
    '/project-workspace/charts.js': 'text/javascript',
    '/project-workspace/markdown.js': 'text/javascript',
    '/project-workspace/tree.js': 'text/javascript',
    '/project-workspace/library.js': 'text/javascript',
    '/project-workspace/screens.js': 'text/javascript',
    '/project-workspace/actions.js': 'text/javascript',
    '/project-workspace/author.js': 'text/javascript',
    '/project-workspace/editor.js': 'text/javascript',
    '/project-workspace/cases.js': 'text/javascript',
    '/project-workspace/matrix.js': 'text/javascript',
    '/project-workspace/tabs.js': 'text/javascript',
    '/project-workspace/app.js': 'text/javascript',
    '/static/vendor/ubuntu-sans/UbuntuSans[wdth,wght].ttf': 'font/ttf',
    '/static/vendor/ubuntu-sans/UbuntuSans-Italic[wdth,wght].ttf': 'font/ttf',
    '/static/vendor/ubuntu-sans/UbuntuSansMono[wght].ttf': 'font/ttf',
    '/static/vendor/ubuntu-sans/UbuntuSansMono-Italic[wght].ttf': 'font/ttf',
    '/static/vendor/ubuntu-sans/LICENCE.txt': 'text/plain',
}


def digest(value):
    return hashlib.sha256(agent_api.encoded(value)).hexdigest()


class Contracts(unittest.TestCase):
    def test_matrix_drafts_require_text_and_an_explicit_review_before_editing(self):
        for name, role in [('preview_matrix', 'inspect'), ('keep_matrix', 'edit')]:
            key = 'project.' + name
            args = dict(design_text='{}', finalist='wide')
            self.assertEqual(operations.by_name(name).who, role)
            if role == 'edit':
                with self.assertRaises(agent_api.AgentAPIError):
                    agent_api.validate_arguments(key, args, version=1)
                args['review'] = 'b' * 64
            agent_api.validate_arguments(key, args, version=1)
            for change in [dict(design_text={}), dict(review=''), dict(save=True), dict(path='design.json')]:
                with self.assertRaises(agent_api.AgentAPIError):
                    agent_api.validate_arguments(key, dict(args, **change), version=1)

    def test_matching_cases_accepts_only_the_selection(self):
        from tuldok_project import v1
        key = 'project.matching_cases'
        published = agent_api.contract(key, 1)
        self.assertEqual(published['input_schema'], v1.capabilities()['operations']['matching_cases']['arguments'])
        self.assertEqual(published['effects'], 'read')
        args = dict(benchmark='validation', subject='baseline', metric='error')
        agent_api.validate_arguments(key, args, version=1)
        agent_api.validate_arguments(key, dict(args, from_plan='a' * 32), version=1)
        for change in (dict(path='scores.json'), dict(plan_id='a' * 32), dict(save=True), dict(benchmark=''),
                       dict(from_plan=''), dict(from_plan='a' * 8), dict(from_plan=['a' * 32])):
            with self.subTest(keys=list(change)), self.assertRaises(agent_api.AgentAPIError):
                agent_api.validate_arguments(key, dict(args, **change), version=1)

    def test_matrix_report_accepts_only_design_text_and_panel_selectors(self):
        from tuldok_project import v1
        key = 'project.matrix_report'
        published = agent_api.contract(key, 1)
        self.assertEqual(published['input_schema'], v1.capabilities()['operations']['matrix_report']['arguments'])
        self.assertEqual(published['effects'], 'read')
        self.assertEqual(operations.by_name('matrix_report').who, 'inspect')
        args = dict(benchmark='study-validation', design_text='{}')
        agent_api.validate_arguments(key, args, version=1)
        agent_api.validate_arguments(key, dict(args, benchmark='study-final', finalist='wide'), version=1)
        for change in (dict(design_text={}), dict(design_text='x' * (2 ** 20 + 1)), dict(save='id'),
                       dict(path='design.json'), dict(finalist=''), dict(benchmark='')):
            with self.subTest(keys=list(change)), self.assertRaises(agent_api.AgentAPIError):
                agent_api.validate_arguments(key, dict(args, **change), version=1)

    def test_training_budget_is_an_inspection_with_exact_flop_strings(self):
        from tuldok_project import v1
        key = 'project.training_budget'
        published = agent_api.contract(key, 1)
        self.assertEqual(published['input_schema'], v1.capabilities()['operations']['training_budget']['arguments'])
        self.assertEqual(published['effects'], 'read')
        self.assertEqual(operations.by_name('training_budget').who, 'inspect')
        runs = [f'{index:032x}' for index in range(17)]
        agent_api.validate_arguments(key, dict(runs=runs[:16], flops='9' * 40), version=1)
        agent_api.validate_arguments(key, dict(runs=runs[:3], repeats=True, step_setting='updates', units=50), version=1)
        for invalid in ({'runs': []}, {'runs': runs}, {'runs': runs[:1] * 2}, {'runs': ['prefix']},
                        {'verify': []}, {'hours': 8761}, {'units': 2 ** 53}, {'flops': 2 ** 53 + 1},
                        {'step_setting': ''}, {'step_setting': 'updates\n'}, {'step_setting': 'a' * 121},
                        {'flops': '1\n'}, {'flops': '0'}, {'flops': '9' * 41}, {'env': {}}):
            with self.subTest(invalid=invalid), self.assertRaises(agent_api.AgentAPIError):
                agent_api.validate_arguments(key, {'runs': runs[:1], **invalid}, version=1)

    def test_case_ranking_requires_a_comparison_and_version_two(self):
        from tuldok_project import v1
        key = 'project.inspect_cases'
        self.assertEqual(agent_api.contract(key, 2)['sha256'],
                         'baa55a62e77a76bb34e859ba4f9f612d15f9d45afe560e9f70af55d2e641b6a9')
        schema = agent_api.contract(key, 3)['input_schema']
        self.assertEqual(schema, v1.capabilities()['operations']['inspect_cases']['arguments'])
        args = dict(benchmark='score', subject='fit-a', metric='error', rank='regression')
        paired = dict(args, baseline='zero')
        agent_api.validate_arguments(key, paired, version=2)
        multiple = dict(paired, also_metrics=['seconds'], limit=2)
        agent_api.validate_arguments(key, multiple, version=3)
        with self.assertRaises(agent_api.AgentAPIError):
            agent_api.validate_arguments(key, multiple, version=2)
        for change in (dict(rank='value'), dict(case='c'), dict(limit=0), dict(limit=51),
                       dict(also_metrics=[]), dict(also_metrics=['x', 'x']), dict(also_metrics=list('abcdefgh'))):
            with self.subTest(change=change), self.assertRaises(agent_api.AgentAPIError):
                agent_api.validate_arguments(key, dict(multiple, **change), version=3)
        agent_api.validate_arguments(key, dict(args, rank='value'), version=2)
        with self.assertRaises(agent_api.AgentAPIError):
            agent_api.validate_arguments(key, paired, version=1)
        for invalid in (args, dict(paired, rank='best'), dict(paired, case='x', case_group='',
                                                              run='a' * 32, baseline_run='b' * 32)):
            with self.subTest(invalid=invalid), self.assertRaises(agent_api.AgentAPIError):
                agent_api.validate_arguments(key, invalid, version=2)

    def test_sampling_and_layer_arguments_need_version_three(self):
        from tuldok_project import v1
        key = 'project.weights_compare'
        self.assertEqual(agent_api.contract(key, 2)['sha256'],
                         'df8b19a3207c06fb0821e303b2322664050fd2bffe933f9ceea54026caf371de')
        local = v1.capabilities()['operations']['weights_compare']
        self.assertEqual(local['arguments'], agent_api.contract(key, 3)['input_schema'])
        self.assertIn('source', local['result_keys'])
        args = dict(run='a' * 32, path='a.safetensors.index.json', other_run='b' * 32,
                    other_path='b.safetensors', sample_per_tensor=64, select_layers=['layer.1'])
        agent_api.validate_arguments(key, args, version=3)
        for version in (1, 2):
            with self.assertRaises(agent_api.AgentAPIError):
                agent_api.validate_arguments(key, args, version=version)
        for invalid in (dict(sample_per_tensor=0), dict(sample_per_tensor=True),
                        dict(select_layers=[]), dict(select_layers=['x', 'x'])):
            with self.assertRaises(agent_api.AgentAPIError):
                agent_api.validate_arguments(key, {**args, **invalid}, version=3)

    def test_continuation_schema_checks_the_checkpoint_coordinates(self):
        from tuldok_project import schema_match, v1
        choice = dict(run='b' * 32, identity='a' * 64, step=0)
        local = v1.capabilities()['operations']
        for name in ('plan', 'request_build'):
            key = 'project.' + name
            schema = agent_api.contract(key, 2)['input_schema']
            self.assertEqual(local[name]['arguments'], agent_api.contract(key, 3)['input_schema'])
            validator = schema_match.validator(schema)
            for step in (0, 2**63 - 1):
                args = dict(targets=['recipes/fit-a'], continuation=dict(choice, step=step))
                self.assertTrue(validator.is_valid(args))
                agent_api.validate_arguments(key, args, version=2)
                with self.assertRaises(agent_api.AgentAPIError):
                    agent_api.validate_arguments(key, args, version=1)
            for change in (dict(step=-1), dict(step=True), dict(step=2**63), dict(step=0.5),
                           dict(run='c' * 31), dict(identity='a' * 64 + '\n'), dict(path='manual')):
                args = dict(targets=['recipes/fit-a'], continuation={**choice, **change})
                with self.subTest(key=key, change=change), self.assertRaises(agent_api.AgentAPIError):
                    agent_api.validate_arguments(key, args, version=2)
                self.assertFalse(validator.is_valid(args))

    def test_original_trainer_needs_version_three(self):
        from tuldok_project import schema_match
        for name, digest in {
            'plan': 'f3cf5fe2026a94bde2652be49acd664a16ed3fd889d16159081e1d0303fe62ca',
            'request_build': '3dc7c6c65d4a409471c1c837f150a8e5baff76b789cf6c477ae23b4f946ab29e',
        }.items():
            key = 'project.' + name
            self.assertEqual(agent_api.contract(key, 2)['sha256'], digest)
            validator = schema_match.validator(agent_api.contract(key, 3)['input_schema'])
            choice = dict(run='b' * 32, identity='a' * 64, step=0)
            args = dict(targets=['recipes/fit-a'], continuation=choice)
            for size in (40, 64):
                choice['parent_commit'] = 'c' * size
                self.assertTrue(validator.is_valid(args))
                agent_api.validate_arguments(key, args, version=3)
                for version in (1, 2):
                    with self.assertRaises(agent_api.AgentAPIError):
                        agent_api.validate_arguments(key, args, version=version)
            for value in (None, 'HEAD', 'a' * 40 + '\n', 'b' * 63):
                choice['parent_commit'] = value
                self.assertFalse(validator.is_valid(args))
                with self.assertRaises(agent_api.AgentAPIError):
                    agent_api.validate_arguments(key, args, version=3)

    def test_installed_research_clients_retain_their_contracts(self):
        catalog = 'b' * 32
        value = agent_api.capabilities(catalog, profile='project_folder')
        latest = agent_api.negotiate(value, catalog)
        for name, digest in RESEARCH_V1.items():
            key = 'project.' + name
            self.assertEqual(agent_api.contract(key, 1)['sha256'], digest, name)
            self.assertEqual(latest[key], 3 if name in ('weights_compare', 'plan', 'request_build', 'inspect_cases') else 2)
            row = next(row for row in value['operations'] if row['id'] == key)
            old, new = row['contracts'][:2]
            updated = operations.by_name(name, contract_version=2)
            self.assertEqual(new['input_schema'], updated.arguments)
            self.assertEqual(new['output_schema']['oneOf'][0]['properties']['result']['required'], list(updated.result))
            for field in ('authority', 'effects', 'retry'):
                self.assertEqual(old[field], new[field])
            if name == 'draft_script':
                self.assertEqual(set(new['input_schema']['properties']) - set(old['input_schema']['properties']),
                                 {'preview', 'device'})
                self.assertEqual(new['output_schema'], old['output_schema'])
            elif name == 'summary':
                self.assertEqual(set(new['input_schema']['properties']) - set(old['input_schema']['properties']),
                                 {'research'})
                self.assertEqual(new['output_schema'], old['output_schema'])
            elif name == 'inspect_cases':
                self.assertEqual(set(new['input_schema']['properties']) - set(old['input_schema']['properties']),
                                 {'rank'})
                self.assertEqual(new['output_schema'], old['output_schema'])
            elif name == 'saved_case':
                self.assertEqual(set(new['input_schema']['properties']) - set(old['input_schema']['properties']),
                                 {'receipt_only', 'expected_report_sha256'})
                self.assertEqual(new['output_schema'], old['output_schema'])
            elif name == 'run':
                self.assertEqual(set(new['input_schema']['properties']) - set(old['input_schema']['properties']),
                                 {'verify_checkpoints'})
                self.assertEqual(updated.result, (*operations.by_name(name).result, 'checkpoint_check'))
            elif name in ('plan', 'request_build'):
                self.assertEqual(set(new['input_schema']['properties']) - set(old['input_schema']['properties']),
                                 {'continuation'})
            else:
                envelope = dict(status=200, result=dict.fromkeys(operations.by_name(name).result))
                agent_api.validate_output(key, envelope, version=1)
                with self.assertRaises(agent_api.AgentAPIError):
                    agent_api.validate_output(key, envelope, version=2)
            row['contracts'] = [old]
        legacy = agent_api.negotiate(value, catalog)
        for name in RESEARCH_V1:
            self.assertEqual(legacy['project.' + name], 1)

    """What is published: unchanged for catalogs, the table for project folders, nothing of the old project mode."""

    def test_the_published_digests_are_unchanged(self):
        for profile, (count, expected) in PUBLISHED.items():
            with self.subTest(profile):
                value = agent_api.capabilities('b' * 32, profile=profile)
                self.assertEqual(len(value['operations']), count)
                self.assertEqual(digest(value), expected)
                self.assertFalse([item['id'] for item in value['operations']
                                  if item['id'].startswith(('project.',) + OLD_MODE)])
        self.assertEqual(digest(agent_api.discovery()), DISCOVERY)

    def test_the_old_project_mode_is_not_published(self):
        with self.assertRaises(agent_api.AgentAPIError) as refused:
            agent_api.capabilities('b' * 32, profile='project')
        self.assertEqual(refused.exception.code, 'registry_invalid')
        folder = agent_api.capabilities('b' * 32, profile='project_folder')
        self.assertFalse([item['id'] for item in folder['operations'] if item['id'].startswith(OLD_MODE)])
        for name in ('project_files.status', 'project_transfer.status'):
            with self.subTest(name), self.assertRaises(agent_api.AgentAPIError):
                agent_api.operation(name)

    def test_the_project_folder_profile_is_the_table(self):
        value = agent_api.capabilities('b' * 32, profile='project_folder')
        self.assertEqual(agent_api.negotiate(value, 'b' * 32).keys(), PROJECT_NAMES | {'context.get', 'identity.get'})
        self.assertEqual({item['id'] for item in value['operations']}, PROJECT_NAMES | {'context.get', 'identity.get'})
        self.assertEqual({item['availability'] for item in value['operations']}, {'available'})
        published = {item['id']: item['contracts'] for item in value['operations']}
        for operation in operations.OPERATIONS:
            with self.subTest(operation.name):
                versions = published['project.' + operation.name]
                expected = [1, 2] if operation.name in RESEARCH_V1 or operation.name == 'decision_review' else [1]
                if operation.name in ('weights_compare', 'plan', 'request_build', 'decision_review', 'inspect_cases'):
                    expected.append(3)
                self.assertEqual([contract['version'] for contract in versions], expected)
                contract = versions[0]
                self.assertEqual(contract['input_schema'], operation.arguments)
                self.assertEqual(contract['authority'], 'owner' if operation.who == 'owner' else 'agent')
                self.assertEqual(contract['effects'], 'mutation' if operation.mutation else 'read')
                self.assertEqual(contract['retry'], 'never' if operation.mutation else 'read')
                success, refusal = contract['output_schema']['oneOf']
                self.assertEqual(success['properties']['result']['required'], list(operation.result))
                self.assertEqual(refusal['properties']['result']['required'], ['error'])
                published_operation = agent_api.operation('project.' + operation.name)
                self.assertEqual((published_operation['method'], published_operation['path']),
                                 ('POST', '/api/project/' + operation.name))
                self.assertEqual(published_operation['description'],
                                 operations.by_name(operation.name, contract_version=versions[-1]['version']).summary)
                self.assertEqual(agent_api.operation(published_operation['mcp_name'])['operation_id'],
                                 'project.' + operation.name)

    def test_a_result_is_checked_against_its_keys(self):
        agent_api.validate_output('project.summary', {'status': 200, 'result': {
            key: None for key in operations.by_name('summary').result} | {'more': 1}})
        with self.assertRaises(agent_api.AgentAPIError):
            agent_api.validate_output('project.summary', {'status': 200, 'result': {'name': 'x'}})
        agent_api.validate_output('project.summary', {'status': 409, 'result': {
            'error': 'No.', 'code': 'not-awaiting', 'problems': [{'message': 'x'}], 'references': ['a/b'], 'files': []}})
        with self.assertRaises(agent_api.AgentAPIError):
            agent_api.validate_output('project.summary', {'status': 409, 'result': {'error': 'No.', 'detail': 'x'}})


class Served(builds_base.BuildCase):
    """BuildCase with a ProjectHost on the copy, served on port 0, an owner and an agent credential."""

    def setUp(self):
        super().setUp()
        from app import make_handler
        from auth_helpers import ExplicitOwnerFixture
        from tuldok_project.host import ProjectHost
        self.host = ProjectHost(self.temporary / 'catalog', self.folder)
        self.addCleanup(self.host.close)
        self.catalog_id = self.host.db.dataset_id
        self.owner = ExplicitOwnerFixture.bootstrap(self.host)
        with self.owner.bound(self.host):
            self.agent = self.host.access.issue({'label': 'Project agent', 'scopes': AGENT_SCOPES})
            self.reader = self.host.access.issue({'label': 'Reader', 'scopes': ['inspect']})
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(self.host))
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base_url = f'http://127.0.0.1:{self.server.server_port}'

    def http(self, path, body=None, token=None, *, contract=None, raw=False):
        token = self.agent['token'] if token is None else token
        headers = {'Authorization': 'Bearer ' + token}
        if body is not None:
            headers['Content-Type'] = 'application/json'
        if contract is not None:
            headers[agent_api.CONTRACT_HEADER] = contract
        request = Request(self.base_url + path, data=None if body is None else json.dumps(body).encode(), headers=headers)
        try:
            response = urlopen(request, timeout=30)
        except HTTPError as error:
            response = error
        with response:
            data = response.read()
            if raw:
                return response.status, response.headers.get('Content-Type'), data
            return response.status, json.loads(data)

    def call(self, name, arguments=None, token=None):
        """POST /api/project/<name> with its contract selected; (status, body)."""
        return self.http('/api/project/' + name, arguments or {}, token,
                         contract=agent_api.selected_header('project.' + name))

    def ok(self, name, arguments=None, token=None):
        status, value = self.call(name, arguments, token)
        self.assertEqual(status, 200, value)
        return value

    def activity(self):
        return self.ok('activity', {'limit': 500})['items']


class Routes(Served):

    def test_usage_attributes_capabilities_and_refusals_to_the_bound_caller(self):
        from queue import Queue
        from tuldok_project import usage

        lines = Queue()
        with mock.patch.dict(os.environ, {usage.LOG_VARIABLE: str(self.temporary / 'usage')}), mock.patch.object(
                usage, '_append', side_effect=lambda path, line: lines.put(json.loads(line))):
            self.assertEqual(self.http('/api/agent/capabilities', token=self.owner.token)[0], 200)
            owner = lines.get(timeout=5)
            self.assertEqual(self.http('/api/project/summary', {})[0], 409)
            agent = lines.get(timeout=5)
        self.assertEqual((owner['caller'], owner['outcome']), ('person', 'done'))
        self.assertEqual((agent['caller'], agent['outcome']), ('agent', 'refused'))
        self.assertTrue(owner['session'] and agent['session'])
        self.assertNotEqual(owner['session'], agent['session'])

    def test_a_request_without_its_contract_is_refused(self):
        self.assertEqual(self.http('/api/project/summary', {})[0], 409)
        status, value = self.http('/api/project/summary', {})
        self.assertEqual(value['code'], 'contract_mismatch')
        status, value = self.call('summary')
        self.assertEqual(status, 200, value)
        self.assertEqual(value['folder'], os.path.realpath(self.folder))

    def test_failed_recipe_keeps_weights_and_names_the_attempt_without_logs(self):
        from tuldok_project import v1

        ref = 'recipes/fit-a'
        self.assertEqual(self.ran(self.build(ref))[-1], (ref, '', 'succeeded'))
        producer = self.runs(ref)[0]['id']
        self.write_code('train.py', 'raise ValueError("missing private calibration")\n')
        self.commit('Break the recipe after publishing weights.')
        self.assertEqual(self.ran(self.build(ref))[-1], (ref, '', 'failed'))
        failed = self.runs(ref)[0]['id']
        original = self.products(ref)
        token = self.reader['token']
        name, path = 'project.decision_review', '/api/project/decision_review'
        args = dict(reference=ref, output='weights')
        for version in (1, 2):
            status, error = self.http(path, args, token, contract=agent_api.selected_header(name, version))
            self.assertEqual((status, error['code']), (400, 'invalid'))
        client = agent_api.AgentClient(self.base_url, token, self.catalog_id)
        report = client.call('project_decision_review', args)
        self.assertEqual(report['status'], 200, report)
        row = report['result']
        self.assertEqual(row['relation'], 'different-attempt')
        self.assertEqual(row['retained']['producer']['run'], producer)
        self.assertEqual(row['retained']['output'], dict(name='weights', verification='not-read'))
        self.assertEqual(row['latest_attempt']['run'], failed)
        self.assertEqual(row['latest_attempt']['state'], 'failed')
        self.assertFalse(row['scientific_verification'])
        for private in ('missing private calibration', 'train.py', 'weights.json', str(self.temporary)):
            self.assertNotIn(private, json.dumps(row))
        detail = client.call('project.progress', dict(run=row['latest_attempt']['run']))
        self.assertIn('missing private calibration', json.dumps(detail['result']))
        pins = dict(args, expected_producer=producer, expected_latest=failed)
        self.assertEqual(client.call(name, pins), report)
        for bad in (dict(pins, expected_latest=producer), dict(pins, expected_producer=failed)):
            denied = client.call(name, bad)
            self.assertEqual((denied['status'], denied['result']['code']), (409, 'stale'))
        with v1.Project(self.folder) as project:
            self.assertEqual(project.decision_review(**pins), row)
            self.assertEqual(project.call('decision_review', **pins), row)
        self.assertEqual(self.products(ref), original)
        self.assertEqual([r['id'] for r in self.runs(ref)], [failed, producer])
        self.assertFalse(self.activity())

    def test_negotiated_decision_review_rechecks_the_exact_interrupted_attempt_read_only(self):
        from access import AccessError
        from tuldok_project import builds
        from test_decision_review import L, P, REF, product, run

        name, path = 'project.decision_review', '/api/project/decision_review'
        old, new = (agent_api.selected_header(name, version) for version in (1, 2))
        base = {'reference': REF, 'output': 'cases'}
        pins = dict(base, expected_latest=L, expected_producer=P)
        token = self.reader['token']
        client = agent_api.AgentClient(self.base_url, token, self.catalog_id)
        self.assertEqual(client.selected_contracts()[name], 3)
        with (mock.patch.object(self.host.service, '_open', return_value=nullcontext(object())) as opened,
              mock.patch.object(builds, 'products', return_value=[product()]) as retained,
              mock.patch.object(builds, 'runs', return_value=[run(state='cancelled')]) as attempts,
              mock.patch.object(self.host.service, '_record_activity',
                                side_effect=AssertionError('An inspect operation must not record work'))):
            self.assertEqual(self.http(path, pins, token)[0], 409)
            for invalid in (pins, dict(base, contract_version=2)):
                status, result = self.http(path, invalid, token, contract=old)
                self.assertEqual((status, result['code']), (400, 'invalid'))
            status, result = self.http(path, pins, 'invalid-test-credential', contract=new)
            self.assertEqual((status, result['code']), (401, 'unauthenticated'))
            with (mock.patch.object(self.host.access, 'require',
                                    side_effect=AccessError('Permission denied.')) as scope,
                  mock.patch.object(self.host.service, 'call', wraps=self.host.service.call) as dispatch):
                status, result = self.http(path, pins, token, contract=new)
                self.assertEqual((status, result['code']), (403, 'forbidden'))
                scope.assert_called_once_with('inspect', name)
                dispatch.assert_not_called()
            opened.assert_not_called()
            retained.assert_not_called()
            attempts.assert_not_called()
            identity = dict(actor_id='a' * 32, kind='agent', label='Reader', scopes=['inspect'])
            with (mock.patch.object(self.host.access, 'require'),
                  mock.patch.object(self.host.access, 'identity', return_value=identity)):
                status, result = self.host.dispatch('decision_review', pins)
                self.assertEqual((status, result['code']), (400, 'invalid'))
            opened.assert_not_called()

            current = client.call('project_decision_review', pins)
            self.assertEqual(current['status'], 200)
            reread = current['result']
            self.assertEqual(reread['latest_attempt']['state'], 'cancelled')
            self.assertEqual(reread['retained']['producer']['run'], P)
            self.assertFalse(reread['scientific_verification'])
            self.assertEqual((200, reread), self.http(path, base, token, contract=old))
            self.assertEqual((200, reread), self.http(path, base, token, contract=new))
            for stale in (dict(pins, expected_latest=P), dict(pins, expected_producer=L)):
                refused = client.call(name, stale)
                self.assertEqual((refused['status'], refused['result']['code']), (409, 'stale'))
                self.assertNotIn('/private/secret', str(refused))

    def test_an_unknown_operation(self):
        status, value = self.http('/api/project/nothing', {}, contract='project.nothing/1/' + 'a' * 64)
        self.assertEqual((status, value['code']), (409, 'contract_mismatch'))
        status, value = self.http('/api/project/nothing', {}, contract=agent_api.selected_header('project.summary'))
        self.assertEqual((status, value['code']), (409, 'contract_mismatch'))
        status, value = self.http('/api/project/summary', {}, contract=agent_api.selected_header('project.status'))
        self.assertEqual((status, value['code']), (409, 'contract_mismatch'))

    def test_an_agent_calling_an_owner_operation_is_refused_and_nothing_is_done(self):
        status, value = self.call('disconnect_environment', {'reference': 'environments/test-python'})
        self.assertEqual((status, value['code']), (403, 'forbidden'))
        environment = self.ok('environment', {'reference': 'environments/test-python'})
        self.assertIsNotNone(environment['interpreter'])
        self.assertEqual(self.activity(), [])
        status, value = self.call('request_build', {'targets': ['datasets/numbers']}, self.reader['token'])
        self.assertEqual((status, value['code']), (403, 'forbidden'))
        status, value = self.call('set_definition', {'reference': 'datasets/numbers', 'text': '{}'},
                                  self.reader['token'])
        self.assertEqual((status, value['code']), (403, 'forbidden'))
        self.assertEqual(self.activity(), [])
        done = self.ok('disconnect_environment', {'reference': 'environments/test-python'}, self.owner.token)
        self.assertEqual(done['disconnected'], 'environments/test-python')

    def test_invalid_arguments(self):
        status, value = self.call('definitions', {'kind': 'nothing', 'more': 1})
        self.assertEqual((status, value['code']), (400, 'invalid'), value)
        self.assertEqual(len(value['problems']), 2)
        self.assertEqual({problem['severity'] for problem in value['problems']}, {'error'})
        status, value = self.http('/api/project/summary', None, contract=agent_api.selected_header('project.summary'))
        self.assertEqual(status, 409)
        request = Request(self.base_url + '/api/project/summary', data=b'{"a":1,"a":2}', headers={
            'Authorization': 'Bearer ' + self.agent['token'], 'Content-Type': 'application/json',
            agent_api.CONTRACT_HEADER: agent_api.selected_header('project.summary')})
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=30)
        self.assertEqual(caught.exception.code, 400)
        self.assertEqual(json.loads(caught.exception.read())['code'], 'invalid')

    def test_a_refusal_arrives_with_its_code_status_and_problems(self):
        status, value = self.call('definition', {'reference': 'recipes/nothing'})
        self.assertEqual((status, value['code']), (404, 'not-found'), value)
        status, value = self.call('set_definition', {'reference': 'datasets/numbers', 'text': '{"format": 1}'})
        self.assertEqual((status, value['code']), (400, 'invalid'), value)
        self.assertTrue(value['problems'])
        self.assertEqual(set(value['problems'][0]), {'severity', 'path', 'pointer', 'message'})
        self.assertEqual(self.activity()[0]['outcome'], 'invalid')
        status, value = self.call('approve_build', {'request': 'abcdef'}, self.owner.token)
        self.assertEqual(status, operations.error_status(value['code']), value)

    def test_a_result_that_breaks_its_keys_is_not_sent_as_a_success(self):
        with mock.patch.object(self.host.service, 'call', return_value={'name': 'Only a name'}):
            status, value = self.call('summary')
        self.assertEqual((status, value['code']), (502, 'contract_output'))
        self.assertNotIn('name', value)

    def test_other_routes_in_folder_mode(self):
        for path, body in (('/api/desktop/research-library', None), ('/api/samples', None),
                           ('/api/workspace/runs', None), ('/api/workspace/projects', None),
                           ('/api/workbench/import', {'text': 'x', 'groups': ['a']}), ('/api/export', None)):
            with self.subTest(path):
                status, value = self.http(path, body)
                self.assertEqual((status, value['code']), (409, 'unavailable'), value)
        status, value = self.http('/api/access/session')
        self.assertEqual((status, value['kind'], value['label']), (200, 'agent', 'Project agent'))
        status, value = self.http('/api/agent/capabilities')
        self.assertEqual((status, value), (200, agent_api.capabilities(self.catalog_id, profile='project_folder')))
        status, value = self.http('/api/agent/operations')
        self.assertEqual((status, value), (200, agent_api.discovery()))
        status, value = self.http('/api/workspace/context')
        self.assertEqual((status, value), (200, {'version': 1, 'mode': 'real', 'dataset_id': self.catalog_id,
                                                 'project_folder': True}))
        status, value = self.http('/api/access/credentials', {'label': 'Another', 'scopes': ['inspect']},
                                  self.owner.token)
        self.assertEqual(status, 201, value)

    def test_the_page(self):
        """The project workspace (spec-w2.md): served for /, /workspaces and /workbench with each of its files."""
        page = (REPOSITORY / 'static' / 'project-workspace.html').read_bytes()
        for path in ('/', '/workspaces', '/workbench', '/project-workspace'):
            status, kind, data = self.http(path, raw=True)
            self.assertEqual((status, kind), (200, 'text/html; charset=utf-8'))
            self.assertEqual(data, page)
        self.assertIn(b'/auth.js', page)
        for path, expected in WORKSPACE_FILES.items():
            with self.subTest(path):
                status, kind, data = self.http(path, raw=True)
                self.assertEqual((status, kind), (200, expected + '; charset=utf-8'))
                source = path.removeprefix('/static/').removeprefix('/')
                self.assertEqual(data, (REPOSITORY / 'static' / source).read_bytes())
                if not path.startswith('/static/vendor/'):
                    self.assertIn(path.encode(), page)
        for path in ('/project-folder', '/project-folder.js', '/project-folder.css', *DECISION_UNLISTED):
            status, value = self.http(path)
            self.assertEqual((status, value), (404, {'error': 'Not found.'}))
        for name in ('project-folder.html', 'project-folder.js', 'project-folder.css'):
            self.assertFalse((REPOSITORY / 'static' / name).exists())

    def test_the_page_files_follow_the_page_rules(self):
        """No external reference, no pinned contract, no markup from text, no inline script or handler."""
        files = {path: (REPOSITORY / 'static' / path.lstrip('/')).read_text(encoding='utf-8')
                 for path in WORKSPACE_FILES if path.endswith(('.js', '.css'))}
        files['/project-workspace.html'] = (REPOSITORY / 'static' / 'project-workspace.html').read_text(encoding='utf-8')
        for path, text in files.items():
            with self.subTest(path):
                self.assertNotRegex(text, r'https?://(?!www\.w3\.org/2000/svg)')
                self.assertNotRegex(text, '[a-f0-9]{64}')
                self.assertNotRegex(text, r'innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function')
        self.assertIn('/api/agent/capabilities', files['/project-workspace/adapter.js'])
        self.assertNotRegex(files['/project-workspace.html'], r'<script(?![^>]*\bsrc=)|\son[a-z]+=|style=')
        self.assertIn("default-src 'self'", files['/project-workspace.html'])
        css = files['/project-workspace/base.css']
        self.assertIn('prefers-color-scheme: dark', css)
        self.assertIn('[data-theme="dark"]', css)
        licence = (REPOSITORY / 'static' / 'vendor' / 'ubuntu-sans' / 'LICENCE.txt').read_text(encoding='utf-8')
        self.assertIn('UBUNTU FONT LICENCE Version 1.0', licence)
        self.assertIn('Canonical Ltd', licence)

    def test_a_folder_that_does_not_open_ends_start_up(self):
        (self.folder / 'datasets' / 'numbers.json').write_text('{"format": ', encoding='utf-8')
        command = [sys.executable, str(REPOSITORY / 'app.py'), '--data', str(self.temporary / 'catalog-2'),
                   '--port', '0', '--project-folder', str(self.folder)]
        finished = subprocess.run(command, capture_output=True, text=True, timeout=120, cwd=REPOSITORY)
        self.assertEqual(finished.returncode, 2, finished.stderr)
        self.assertIn('datasets/numbers.json', finished.stderr)
        finished = subprocess.run(command + ['--project-root', 'a=/tmp'], capture_output=True, text=True,
                                  timeout=120, cwd=REPOSITORY)
        self.assertEqual(finished.returncode, 2, finished.stderr)
        self.assertIn('--project-folder', finished.stderr)


class Clients(Served):

    def test_reviewed_benchmark_variant_requires_edit_and_never_executes(self):
        reader = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        editor = agent_api.AgentClient(self.base_url, self.agent['token'], self.catalog_id)
        reader.bootstrap()
        editor.bootstrap()
        self.write_code('alternative.py', 'raise AssertionError("no execution during review")')
        args = dict(parent='benchmarks/score', name='paired', append=['--matched', '{benchmark.name}'],
                    cases=8, module='alternative', description='Exploratory results.')
        proposal = reader.call('project.draft_benchmark_variant', args)['result']
        self.assertEqual(json.loads(proposal['text'])['run']['command'][-1], '{benchmark.name}')
        self.assertEqual(json.loads(proposal['text'])['run']['sources'], ['alternative.py', 'score.py', 'common.py'])
        keep = dict(args, review=proposal['review'])
        self.assertEqual(reader.call('project.keep_benchmark_variant', keep)['status'], 403)
        self.assertEqual(editor.call('project.keep_benchmark_variant', dict(keep, cases=4))['status'], 409)
        changed = dict(keep, description='Registered results.')
        self.assertEqual(editor.call('project.keep_benchmark_variant', changed)['status'], 409)
        self.assertEqual(self.ok('status', {})['unsaved'], [])
        response = editor.call('project.keep_benchmark_variant', keep)
        self.assertEqual(response['result'], dict(reference='benchmarks/paired', unsaved=True))
        self.assertEqual(self.ok('definition', {'reference': 'benchmarks/paired'})['text'], proposal['text'])
        self.assertFalse((self.folder / 'benchmarks/paired.json').exists())
        self.assertEqual(self.ok('runs', {})['runs'], [])

    def draft(self, args, token=None):
        return self.http('/api/project/draft_script', args, token,
                         contract=agent_api.selected_header('project.draft_script', 2))

    def test_capture_stages_exact_step_and_runtime_with_edit_permission(self):
        from tuldok_project import v1
        self.write_code('capture.py', 'raise AssertionError("do not execute")\n')
        command = ['python', 'capture.py', '{output}', '--', 'two words', '9007199254740993']
        draft = v1.capture_script(self.folder, 'captured', command, outputs={'cases': 'cases.csv'},
                                  interpreter=sys.executable, seconds=17, environment='captured')
        args = {'preview': json.dumps(draft)}
        header = agent_api.selected_header('project.draft_script', 1)
        self.assertEqual(self.http('/api/project/draft_script', args, contract=header)[0], 400)
        self.assertEqual(self.draft(args, self.reader['token'])[0], 403)
        for invalid in (dict(args, device='cpu'), dict(args, name='replace'), dict(args, local_files={}),
                        dict(args, command=['python', 'other.py']), {'preview': '[]'},
                        {'preview': '{"a":0,"a":1}'}, {'preview': 'not JSON'}):
            self.assertEqual(self.draft(invalid)[0], 400)
        for changed in (dict(draft, target='steps/wrong'),
                        dict(draft, save_identity=dict(draft['save_identity'], project='a' * 32))):
            status, problem = self.draft({'preview': json.dumps(changed)})
            self.assertEqual((status, problem.get('code')), (409, 'stale'), problem)
        self.assertEqual(self.ok('status')['unsaved'], [])
        with mock.patch('tuldok_project.environments.probe', side_effect=AssertionError):
            status, result = self.draft(args)
        self.assertEqual(status, 200, result)
        self.assertEqual(result['definition'], draft['definition'])
        self.assertEqual(result['environment'], draft['environment'])
        self.assertEqual(self.draft(args)[0], 409)
        self.assertEqual(set(self.ok('status')['unsaved']), {'steps/captured', 'environments/captured'})
        for name in ('steps/captured', 'environments/captured'):
            self.assertFalse((self.folder / (name + '.json')).exists())
        self.assertEqual(self.ok('runs')['runs'], [])
        self.assertEqual(self.ok('build_requests')['requests'], [])

    def test_cuda_capture_and_manual_draft_do_not_contact_the_device(self):
        from tuldok_project import v1
        self.write_code('cuda.py', 'raise AssertionError("do not execute")\n')
        options = dict(command=['python', 'cuda.py', '{output}'], outputs={'scores': 'scores.json'},
                       device='cuda', environment='trial-gpu', packages={'torch': '2.5.1'})
        draft = v1.preview_script(self.folder, 'pilot', **options, for_save=True)
        with mock.patch('tuldok_project.environments.probe', side_effect=AssertionError):
            self.assertEqual(self.draft(dict(options, name='wrong', packages={}))[0], 400)
            status, result = self.draft({'preview': json.dumps(draft)})
            self.assertEqual(status, 200, result)
            self.assertEqual(result['definition'], draft['definition'])
            self.assertEqual(self.draft(dict(options, name='manual'))[0], 409)
            self.ok('save')
            status, same = self.draft(dict(options, name='manual'))
            self.assertEqual(status, 200, same)
            self.assertEqual(same['definition']['run'], draft['definition']['run'])
        self.assertTrue(same['definition']['run']['resources']['gpu'])
        self.assertEqual(self.ok('runs')['runs'], [])
        self.assertEqual(self.ok('build_requests')['requests'], [])

    def test_study_draft_is_an_edit_and_cannot_execute_or_publish(self):
        reader = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        editor = agent_api.AgentClient(self.base_url, self.agent['token'], self.catalog_id)
        reader.bootstrap()
        editor.bootstrap()
        args = dict(name='audit', command=['python', 'score.py', '{output}'], environment='test-python',
                    outputs={'results': 'values.json'}, study=dict(subjects=[dict(name='first')],
                    metrics=[dict(id='share', title='Share', better='none')]))
        self.assertEqual(reader.call('project.draft_script', args)['status'], 403)
        with self.assertRaises(agent_api.AgentAPIError):
            editor.call('project.draft_script', dict(args, publish_results='audit'))
        self.assertEqual(self.call('draft_script', dict(args, publish_results='audit'))[0], 400)
        drafted = editor.call('project.draft_script', args)
        self.assertEqual(drafted['status'], 200, drafted)
        self.assertEqual(drafted['result']['target'], 'benchmarks/audit')
        self.assertEqual(self.ok('status', {})['unsaved'], ['benchmarks/audit'])
        self.assertFalse((self.folder / 'benchmarks/audit.json').exists())
        self.assertEqual(editor.call('project.save', dict(publish_results='audit'))['status'], 403)
        self.assertEqual(self.ok('runs', {})['runs'], [])
        self.assertEqual(self.ok('build_requests', {})['requests'], [])

    def test_inspector_can_record_and_challenge_counts_without_requesting_work(self):
        self.build_all()
        before = self.runs()
        client = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        client.bootstrap()
        rule = dict(benchmark='score', subject='zero', metric='error', above=0.524071)
        request = dict(validation=['benchmarks/score'], count_above=[rule])
        saved = client.call('project.evidence', request)
        self.assertEqual(saved['status'], 200, saved)
        self.assertEqual(saved['result']['counts'], [dict(rule, count=1, cases=6)])
        note = client.call('project.handoff', request)['result']['markdown']
        self.assertIn('| 0.524071 | 1/6 |', note)
        study = dict(question='Change?', outcome='One miss', evidence='Control', limitation='Small',
                     next_experiment='Repeat')
        source = client.call('project.handoff', dict(request, study=study))['result']['markdown']
        review = client.call('project.resume', dict(receipt=source, report=True))['result']['study_review']
        redirected = dict(study, next_experiment='Check the reference first')
        revised = client.call('project.handoff', dict(study=redirected, review=review))
        self.assertEqual(revised['result'], client.call('project.handoff', dict(request, study=redirected))['result'])
        self.assertEqual(client.call('project.handoff', dict(study=study, review=dict(review, checksum='1' * 64)))
                         ['status'], 409)
        self.assertEqual(client.call('project.resume', dict(receipt=note.replace('1/6', '2/6')))['status'], 400)
        checked = client.call('project.resume', dict(receipt=note))['result']
        self.assertEqual(checked['receipt_check']['matched_observation_rows'], 24)
        bank, = checked['shared_inputs']['shared']
        self.assertEqual(bank['reference'], 'datasets/numbers')
        self.assertCountEqual([c['run'] for c in bank['consumers']], [f['run'] for f in checked['files']])
        self.assertFalse(any('values' in f for f in checked['files']))
        inline = client.call('project.resume', dict(receipt=note, observations=True))['result']
        for item in inline['files']:
            self.assertEqual(item['values'], json.loads(Path(item['path']).read_bytes())['values'])
        self.assertEqual(checked['count_checks'][0]['state'], 'matched')
        saved['result']['counts'][0]['count'] = 2
        wrong = client.call('project.resume', dict(receipt=json.dumps(saved['result'])))['result']
        self.assertEqual(wrong['count_checks'][0]['state'], 'different')
        self.assertEqual(self.runs(), before)

    def test_inspector_can_follow_a_miss_but_cannot_substitute_a_newer_run(self):
        rule = dict(title='Require exact predictions', subject='fit-a', metric='error', at_most=0)
        control = dict(rule, title='Control ceiling', subject='zero', at_most=2)
        self.edit('benchmarks/score', lambda doc: doc.update(assessment=dict(objectives=[rule, control])))
        self.commit('Require exact predictions and bound the control.')
        self.build_all()
        before = self.runs()
        client = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        client.bootstrap()
        report = client.call('project.assess', dict(benchmark='score'))['result']
        maximum = report['objectives'][1]['limiting_case']
        self.assertEqual(maximum['kind'], 'maximum')
        checked = client.call('project.inspect_cases', maximum['selection'])['result']
        self.assertEqual(checked['rows'][0]['value'], maximum['value'])
        self.assertEqual(checked['lineage'][0]['run'], maximum['selection']['run'])
        example = report['objectives'][0]['examples'][0]
        query = example['selection']
        answer = client.call('project.inspect_cases', query)
        self.assertEqual(answer['status'], 200, answer)
        detail = answer['result']
        self.assertEqual(detail['rows'][0]['value'], example['value'])
        self.assertEqual(detail['lineage'][0]['run'], query['run'])
        self.assertFalse(detail['trace'])
        self.assertIn('predictions.json', detail['reason'])
        ranked = client.call('project.inspect_cases', dict(benchmark='score', subject='fit-a', baseline='zero',
                             metric='error', rank='regression', also_metrics=['seconds'], limit=1))
        self.assertEqual(ranked['status'], 200, ranked)
        for page in (ranked['result'], ranked['result']['additional']['seconds']):
            self.assertEqual(len(page['rows']), 1, page)
            self.assertEqual(page['lineage'][0]['run'], query['run'])
        refused = client.call('project.inspect_cases', dict(query, run='0' * 32))
        self.assertEqual(refused['status'], 409, refused)
        self.assertEqual(refused['result']['code'], 'stale')
        self.assertEqual(self.runs(), before)

    def test_inspector_lists_a_named_experiment(self):
        self.assertTrue(self.build('steps/gpu-one', extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        client = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        client.bootstrap()
        for operation, options in [('runs', {'limit': 1}), ('products', {})]:
            with self.subTest(operation=operation):
                plain = client.call('project.' + operation, dict(reference='gpu-one', **options))
                qualified = client.call('project.' + operation, dict(reference='steps/gpu-one', **options))
                self.assertEqual(plain['status'], 200, plain)
                self.assertEqual(len(plain['result'][operation]), 1)
                self.assertEqual(plain['result'], qualified['result'])

    def test_inspector_reads_a_pinned_figure_by_name(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="40"><title>Loss</title></svg>'
        self.write_code('draw.py', f'from pathlib import Path\nimport sys\nPath(sys.argv[1]).write_text({svg!r})\n')
        self.edit('steps/gpu-one', lambda doc: doc['run'].update(
            command=['python', 'draw.py', '{output}/plot.svg'], resources={'gpu': False},
            outputs={'plot': {'path': 'plot.svg', 'role': 'file'}}, sources=['draw.py']))
        built = self.build('steps/gpu-one', scratch=True)
        self.assertTrue(built['ok'], built)
        client = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        client.bootstrap()
        before = self.runs()
        args = dict(run=built['steps'][0]['run_id'], output='plot', sha256=hashlib.sha256(svg.encode()).hexdigest())
        response = client.call('project.output_figure', args)
        self.assertEqual(response['status'], 200, response)
        self.assertEqual(response['result']['title'], 'Loss')
        self.assertEqual(response['result']['source']['file_sha256'], args['sha256'])
        denied = client.call('project.output_figure', dict(args, sha256='f' * 64))
        self.assertEqual(denied['status'], 409, denied)
        self.assertEqual(denied['result']['code'], 'stale')
        self.assertEqual(self.runs(), before)

    def test_inspector_compares_step_columns_without_approval_or_a_benchmark(self):
        self.write_code('classes.py', "from pathlib import Path\nimport sys\n"
                        "Path(sys.argv[1]).write_text('item,answer,a,b\\n0007,X,Y,X\\n')\n")
        self.edit('steps/gpu-one', lambda doc: doc['run'].update(
            command=['python', 'classes.py', '{output}/cases.csv'], resources={'gpu': False},
            outputs={'cases': {'path': 'cases.csv', 'role': 'file'}}, sources=['classes.py']))
        built = self.build('steps/gpu-one', scratch=True)
        self.assertTrue(built['ok'], built)
        run = built['steps'][0]['run_id']
        client = agent_api.AgentClient(self.base_url, self.reader['token'], self.catalog_id)
        client.bootstrap()
        args = dict(run=run, output='cases')
        compare = dict(args, key='item', truth='answer', prediction='a', baseline='b')
        filtered = client.call('project.output_table', dict(args, where=[
            dict(column='item', value='0007'), dict(column='a', different_from='b')]))
        self.assertEqual(filtered['status'], 200, filtered)
        self.assertEqual(filtered['result']['rows'], [['0007', 'X', 'Y', 'X']])
        reply = client.call('project.output_table', dict(args, compare=compare))
        self.assertEqual(reply['status'], 200, reply)
        self.assertEqual(reply['result']['rows'], [['0007', 'X', 'X', 'Y', 'regressed']])
        draft = dict(args, compare=compare, case='0007', reasoning='A regression.', limitation='One case.',
                     next_experiment='Inspect neighbours.')
        refused = client.call('project.case_note', draft)
        self.assertEqual(refused['status'], 409, refused)
        self.assertEqual(refused['result']['code'], 'stale')
        self.commit('Use the ordinary CSV from Git.')
        review = client.call('project.check_trials', dict(run=run))
        self.assertEqual(review['status'], 200, review)
        self.assertEqual(review['result']['state'], 'needs-build')
        selection = review['result']['review']
        by_name = client.call('project.check_trials', dict(run='steps/gpu-one'))
        self.assertEqual(by_name['result']['review'], selection)
        again = client.call('project.check_trials', dict(review=selection))
        self.assertEqual(again['result']['review'], selection)
        stale = client.call('project.check_trials', dict(review=dict(selection, checksum='0' * 64)))
        self.assertEqual(stale['result']['code'], 'stale')
        self.assertEqual(len(self.runs()), 1)
        made = cli('build', self.folder, 'steps/gpu-one', '--recover', '--yes')
        self.assertEqual(made.returncode, 0, made.stderr)
        current = self.products('steps/gpu-one')[0]['run_id']
        draft['run'] = compare['run'] = current
        checked_trial = client.call('project.check_trials', dict(review=selection))['result']
        self.assertEqual(checked_trial['state'], 'matched')
        self.assertEqual(checked_trial['files'][0]['original']['run'], run)
        study = dict(question='Why?', outcome='A miss', evidence='Previous report', limitation='One case',
                     next_experiment='Repeat')
        draft_note = client.call('project.handoff', dict(validation=['steps/gpu-one'], study=study))
        self.assertEqual(draft_note['status'], 200, draft_note)
        reviewed = client.call('project.output_table', dict(run=current, output='cases', compare=compare,
                                                             outcome='regressed', review=True, limit=1))
        self.assertEqual(reviewed['status'], 200, reviewed)
        by_step = client.call('project.output_table', dict(run='steps/gpu-one', output='cases',
                              compare=dict(compare, run='steps/gpu-one'), outcome='regressed', review=True, limit=1))
        self.assertEqual(by_step['status'], 200, by_step)
        self.assertEqual(by_step['result'], reviewed['result'])
        page = reviewed['result']
        table_review = page.pop('review')
        self.assertEqual(table_review['validation'], ['steps/gpu-one'])
        cited = client.call('project.check_trials', dict(review=selection, cite_trials=True))['result']['receipt']
        captured = client.call('project.evidence', dict(validation=['steps/gpu-one'], trials=[run]))
        self.assertEqual(captured['result'], cited)
        self.assertEqual(cited['runs']['steps/gpu-one']['trial']['run'], run)
        carried = client.call('project.handoff', dict(study=study, review=table_review, trials=[run]))
        self.assertEqual(carried['status'], 200, carried)
        request = dict(receipt=carried['result']['markdown'], table={'saved': True})
        resumed = client.call('project.resume', request)['result']
        optional = client.call('project.resume', dict(request, table={'saved': 'if-present'}))
        self.assertEqual(optional['status'], 200, optional)
        self.assertEqual(optional['result'], resumed)
        self.assertEqual(resumed['table'], page)
        self.assertEqual(resumed['receipt_check'], dict(all_files_matched=True,
                                                        inputs_sha256=cited['validation_inputs']))
        plans = [row['plan_id'] for row in self.runs() if row['id'] == current]
        historical = client.call('project.resume', dict(request, from_plans=plans))
        self.assertEqual(historical['status'], 200, historical)
        self.assertEqual(historical['result']['table'], page)
        self.assertEqual(historical['result']['receipt_check'], resumed['receipt_check'])
        self.assertEqual(historical['result']['trial_matches']['steps/gpu-one']['trial'], run)
        self.assertNotIn('review', historical['result']['plan'])
        scratch = [row['plan_id'] for row in self.runs() if row['id'] == run]
        refused = client.call('project.resume', dict(request, from_plans=scratch))
        self.assertEqual(refused['result']['code'], 'not-found')
        self.assertFalse(self.ok('build_requests', {})['requests'])
        changed = client.call('project.handoff', dict(study=study, review=dict(table_review, checksum='0' * 64)))
        self.assertEqual(changed['result']['code'], 'stale')
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        choice = dict(target='gpu-one', output='cases', columns=['item', 'answer'])
        second = path.with_name('correction.md')
        with_view = client.call('project.handoff', dict(validation=['steps/gpu-one'], note=second.name,
                                                        study=dict(study, view=choice)))
        self.assertEqual(with_view['status'], 200, with_view)
        receipt = with_view['result']['markdown']
        viewed = client.call('project.resume', dict(receipt=receipt, table={'saved': True}))
        self.assertEqual(viewed['result']['table']['display']['rows'], [['0007', 'X']])
        self.assertIn(' --note correction.md --summary', receipt)
        self.assertFalse(second.exists())
        second.write_text(receipt)
        path.write_text(draft_note['result']['markdown'])
        named = client.call('project.saved_case', dict(note=second.name))['result']
        self.assertEqual(named['path'], second.name)
        request = dict(note=second.name, check=named['study']['checksum'], view=True)
        view = client.call('project.saved_case', request)['result']['study']
        self.assertEqual(view['comparison']['table'], viewed['result']['table'])
        self.assertEqual(client.call('project.saved_case', dict(check=request['check']))['result']['code'], 'stale')
        self.commit('Save the named validation study.')
        linked = client.call('project.case_note', dict(draft, studies=[request]))
        self.assertEqual(linked['status'], 200, linked)
        opened = client.call('project.open_case_note', dict(receipt=linked['result']['markdown']))
        self.assertEqual(opened['result']['selection']['studies'], [request])
        stale = client.call('project.case_note', dict(draft, studies=[dict(request, check='a' * 64)]))
        self.assertEqual(stale['result']['code'], 'stale')
        self.assertFalse(self.ok('build_requests', {})['requests'])
        second.unlink()
        self.assertEqual(client.call('project.saved_case', request)['result']['code'], 'not-found')
        found = client.call('project.saved_case', {})['result']['study']
        self.assertEqual(found['question'], study['question'])
        verified = client.call('project.saved_case', dict(check=found['checksum']))['result']['study']
        self.assertEqual(verified['comparison']['state'], 'matched')
        path.unlink()
        self.assertEqual(checked_trial['receipt']['runs']['steps/gpu-one']['run'], current)
        selected = dict(receipt=json.dumps(checked_trial['receipt']), table=dict(target='steps/gpu-one', output='cases'))
        inspected = client.call('project.resume', selected)
        self.assertEqual(inspected['status'], 200, inspected)
        self.assertEqual(inspected['result']['table']['source']['run'], current)
        self.assertEqual(inspected['result']['files'][0]['original']['run'], current)
        self.assertIsNone(inspected['result']['files'][0]['original']['path'])
        self.assertEqual(inspected['result']['table']['rows'], [['0007', 'X', 'Y', 'X']])
        selected['table']['target'] = 'gpu-one'
        self.assertEqual(client.call('project.resume', selected)['result']['table'], inspected['result']['table'])
        selected['table']['compare'] = dict(target='gpu-one', output='cases', key='item', truth='answer',
                                            prediction='a', baseline='b')
        pair = client.call('project.resume', selected)
        self.assertEqual(pair['result']['table']['rows'], reply['result']['rows'])
        selected['table']['compare']['target'] = 'gpu-two'
        self.assertEqual(client.call('project.resume', selected)['result']['code'], 'invalid')
        del selected['table']['compare']
        selected['table']['target'] = 'gpu-two'
        self.assertEqual(client.call('project.resume', selected)['result']['code'], 'invalid')
        self.assertEqual(len(self.runs()), 2)
        note = client.call('project.case_note', draft)
        self.assertEqual(note['status'], 200, note)
        checked = client.call('project.open_case_note', dict(receipt=note['result']['markdown']))
        self.assertEqual(checked['status'], 200, checked)
        self.assertEqual(checked['result']['page']['rows'], reply['result']['rows'])
        report = client.call('project.resume', dict(receipt=note['result']['markdown'], report=True))
        self.assertEqual(report['result']['decision'], checked['result'])
        path = self.folder / 'notes' / note['result']['path']
        path.parent.mkdir(exist_ok=True)
        update = client.call('project.case_followup', dict(receipt=note['result']['markdown'],
                             outcome='Shared examples.', evidence='See study.', limitation='Two cases.',
                             next_experiment='Add controls.'))
        self.assertEqual(update['status'], 200, update)
        self.assertTrue(update['result']['markdown'].startswith(note['result']['markdown']))
        self.assertFalse(path.exists())
        self.write_code('report.json', json.dumps(self.ok('evidence', {'validation': ['steps/gpu-one']})))
        self.commit('Commit the comparison separately.')
        draft_link = client.call('project.case_link', dict(receipt=update['result']['markdown'],
                                 followup=1, path='report.json'))
        self.assertEqual(draft_link['status'], 200, draft_link)
        combined = client.call('project.case_followup', dict(receipt=note['result']['markdown'],
                               outcome='Shared examples.', evidence='See study.', limitation='Two cases.',
                               next_experiment='Add controls.', comparison='report.json'))
        self.assertEqual(combined['result'], draft_link['result'])
        self.assertFalse(path.exists())
        linked = client.call('project.resume', dict(receipt=draft_link['result']['markdown'], followup=1))
        self.assertEqual(linked['status'], 200, linked)
        self.assertEqual(linked['result']['state'], 'matched')
        self.assertEqual(linked['result']['citation']['runs'], draft_link['result']['runs'])
        path.write_text(note['result']['markdown'])
        case = client.call('project.summary', dict(research={}))['result']['research']
        self.assertEqual((case['kind'], case['state'], case['followup_count']), ('case', 'unchecked', 0))
        self.assertEqual(case['author']['limitation'], 'One case.')
        path.write_text(update['result']['markdown'])
        changed = client.call('project.summary', dict(research={}))['result']['research']
        self.assertNotEqual(changed['verify'], case['verify'])
        self.assertEqual(changed['author'], case['author'])
        self.assertEqual(changed['latest_followup']['limitation'], 'Two cases.')
        path.write_text(note['result']['markdown'])
        self.commit('Share the validation decision.')
        saved = client.call('project.saved_case', {})
        self.assertEqual(saved['status'], 200, saved)
        self.assertEqual(saved['result']['decision']['state'], 'unchecked')
        refusal = client.call('project.saved_case', dict(check=saved['result']['decision']['checksum'],
                                                         receipt_only=True))
        self.assertEqual((refusal['status'], refusal['result']['code']), (400, 'invalid'))
        check = client.call('project.saved_case', dict(check=saved['result']['decision']['checksum']))
        self.assertEqual(check['status'], 200, check)
        self.assertEqual(check['result']['decision'], dict(**checked['result'], receipt=path.read_text()))
        args = dict(receipt=note['result']['markdown'], reference='steps/check-a', question='Inspect a?',
                    command=[*checked['result']['command'], 'a'])
        preview = client.call('project.draft_case_variant', args)
        self.assertEqual(preview['status'], 200, preview)
        keep = dict(args, review=preview['result']['review'])
        self.assertEqual(client.call('project.keep_case_variant', keep)['status'], 403)
        editor = agent_api.AgentClient(self.base_url, self.agent['token'], self.catalog_id)
        editor.bootstrap()
        self.assertEqual(editor.call('project.keep_case_variant', keep)['status'], 200)
        self.assertEqual(self.ok('definition', {'reference': 'steps/check-a'})['text'], preview['result']['text'])
        self.ok('save', {})
        self.commit('Keep the new step separate from the original.')
        Path(self.products('steps/gpu-one')[0]['directory'], 'cases.csv').unlink()
        missing = client.call('project.saved_case', dict(check=saved['result']['decision']['checksum']))
        self.assertEqual(missing['status'], 200, missing)
        plan = missing['result']['decision']['rebuild']
        self.assertEqual(plan['targets'], ['steps/gpu-one'])
        self.assertEqual(plan['counts']['build'], 1)
        request = dict(targets=plan['targets'], review=plan['review'], recover=True)
        self.assertEqual(client.call('project.request_build', request)['status'], 403)
        self.assertEqual(self.ok('build_requests')['requests'], [])
        self.assertEqual(len(self.runs()), 2)

        # The inspect client only needs the committed manifest and named report.
        manifest = self.folder / 'tuldok.json'
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), code_root='..')))
        second.write_text(receipt)
        self.commit('Include the named study under the code root.')
        source = dict(receipt=path.read_text(), from_study=second.name, check=named['study']['checksum'])
        applied = client.call('project.case_followup', source)
        self.assertEqual(applied['status'], 200, applied)
        self.assertIn('project/notes/correction.md', applied['result']['markdown'])
        self.assertEqual(applied['result']['validation'], ['steps/gpu-one'])
        self.assertEqual(path.read_text(), source['receipt'])
        with self.assertRaises(agent_api.AgentAPIError):
            client.call('project.case_followup', dict(source, outcome='replacement'))
        for change, code in [(dict(check='0' * 64), 'stale'), (dict(from_study='../correction.md'), 'invalid')]:
            denied = client.call('project.case_followup', dict(source, **change))
            self.assertEqual(denied['result']['code'], code)

    def test_an_agent_client_reads_and_edits(self):
        client = agent_api.AgentClient(self.base_url, self.agent['token'], self.catalog_id)
        started = client.bootstrap()
        self.assertEqual(set(started['operations']), PROJECT_NAMES | {'context.get', 'identity.get'})
        summary = client.call('project.summary', {})
        self.assertEqual(summary['status'], 200, summary)
        self.assertEqual(summary['result']['project_id'], self.project_id)
        recipes = client.call('project_definitions', {'kind': 'recipe'})['result']['definitions']
        self.assertEqual({row['reference'] for row in recipes}, {'recipes/fit-a', 'recipes/fit-b'})
        planned = client.call('project.plan', {'targets': ['recipes/fit-a']})['result']
        self.assertIn('recipes/fit-a', [step['reference'] for step in planned['steps']])
        definition = client.call('project.definition', {'reference': 'datasets/numbers'})['result']
        document = json.loads(definition['text'])
        document['title'] = 'A few numbers, edited by an agent'
        edited = client.call('project.set_definition', {'reference': 'datasets/numbers',
                                                        'text': json.dumps(document, indent=2) + '\n'})
        self.assertEqual(edited['status'], 200, edited)
        self.assertEqual(edited['result']['title'], 'A few numbers, edited by an agent')
        self.assertTrue(edited['result']['unsaved'])
        [row] = self.activity()
        self.assertEqual((row['operation'], row['outcome'], row['actor']['kind']), ('set_definition', 'done', 'agent'))
        refused = client.call('project.definition', {'reference': 'recipes/nothing'})
        self.assertEqual((refused['status'], refused['result']['code']), (404, 'not-found'))
        refused = client.call('project.approve_build', {'request': 'abcdef'})
        self.assertEqual((refused['status'], refused['result']['code']), (403, 'forbidden'))
        with self.assertRaises(agent_api.AgentAPIError):
            client.call('project.definitions', {'kind': 'nothing'})  # refused before anything is sent

    def test_the_owner_client(self):
        client = agent_api.ProjectFolderOwnerClient(self.base_url, self.owner.token, self.catalog_id)
        started = client.bootstrap()
        self.assertEqual(set(started['operations']), PROJECT_NAMES)
        self.assertEqual(client.call('project.summary', {})['status'], 200)
        self.assertEqual(client.call('project_environments', {})['status'], 200)
        with self.assertRaises(agent_api.AgentAPIError) as caught:
            client.call('context.get', {})
        self.assertEqual(caught.exception.code, 'operation_unsupported')
        with self.assertRaises(agent_api.AgentAPIError) as caught:
            agent_api.ProjectFolderOwnerClient(self.base_url, self.agent['token'], self.catalog_id).bootstrap()
        self.assertEqual(caught.exception.code, 'unauthenticated')


class Requests(Served):

    def test_only_negotiated_calls_can_review_and_submit_a_continuation(self):
        from test_tuldok_project_continuation import FIT, TRAINER
        from tuldok_log import checkpoints

        self.write_code('train.py', TRAINER)
        self.commit('Write a checkpoint and stop.')
        self.assertEqual(self.ran(self.build(FIT))[-1], (FIT, '', 'failed'))
        run = self.runs(FIT)[0]
        item = checkpoints.inspect_checkpoint(Path(run['directory']) / 'output', 2)
        selection = dict(run=run['id'], step=2, identity=item.identity)
        options = dict(targets=[FIT], continuation=selection)
        for name in ('plan', 'request_build'):
            status, refusal = self.call(name, options)
            self.assertEqual((status, refusal['code']), (400, 'invalid'))
        self.assertEqual(self.ok('build_requests')['requests'], [])
        client = agent_api.AgentClient(self.base_url, self.agent['token'], self.catalog_id)
        reviewed = client.call('project.plan', options)['result']
        self.assertEqual(reviewed['continuation'], selection)
        requested = client.call('project.request_build', dict(options, review=reviewed['review']))['result']
        self.assertEqual(requested['state'], 'awaiting-approval')
        self.assertEqual(requested['covers']['continuation'], selection)
        self.assertEqual(len(self.runs(FIT)), 1)
        self.write_code('train.py', 'raise Exception("changed trainer")')
        selection['parent_commit'] = run['commit']
        pinned = client.call('project.plan', options)['result']
        self.assertNotEqual(reviewed['review'], pinned['review'])
        requested = client.call('project.request_build', dict(options, review=pinned['review']))['result']
        self.assertEqual(requested['covers']['continuation'], selection)
        self.assertEqual(requested['state'], 'awaiting-approval')
        self.assertEqual(len(self.runs(FIT)), 1)

    def test_an_agent_requests_a_build_and_the_owner_approves_it(self):
        requested = self.ok('request_build', {'targets': ['datasets/numbers']})
        self.assertEqual(requested['state'], 'awaiting-approval')
        self.assertEqual(requested['requested_by']['kind'], 'agent')
        status_args = {'request': requested['id']}
        pending = self.ok('build_request_status', status_args, self.reader['token'])
        self.assertEqual((pending['id'], pending['state'], pending['ended'], pending['runs']),
                         (requested['id'], 'awaiting-approval', False, []))
        status, value = self.call('approve_build', {'request': requested['id']})
        self.assertEqual((status, value['code']), (403, 'forbidden'))
        approved = self.ok('approve_build', {'request': requested['id']}, self.owner.token)
        self.assertEqual(approved['state'], 'queued')
        shown = self.ok('wait_build', {'request': requested['id'], 'seconds': 20}, self.reader['token'])
        self.assertTrue(shown.pop('ended'))
        self.assertEqual(shown, self.ok('build_request', {'request': requested['id']}))
        self.assertEqual(shown['state'], 'succeeded', shown)
        self.assertEqual([row['id'] for row in self.ok('build_requests')['requests']], [requested['id']])
        self.assertTrue(shown['runs'])
        collected = self.ok('build_request_status', status_args, self.reader['token'])
        self.assertEqual((collected['project_id'], collected['id'], collected['state'],
                          collected['ended'], collected['runs_truncated']),
                         (pending['project_id'], requested['id'], 'succeeded', True, False))
        self.assertEqual({row['id'] for row in collected['runs']}, {row['id'] for row in shown['runs']})
        self.assertTrue(all(set(row) == {'id', 'state', 'exit_status'} for row in collected['runs']))
        run = self.ok('run', {'run': shown['runs'][0]['id']})
        self.assertEqual(run['state'], 'succeeded')
        self.assertIn('BUILDABLE_LABEL', run['env_names'])
        progress = self.ok('progress', {'run': run['id']})
        self.assertTrue(progress['ended'])
        self.assertEqual(progress['run']['id'], run['id'])
        status, value = self.call('request_build', {'targets': ['datasets/numbers']})
        self.assertEqual((status, value['code']), (409, 'nothing-to-build'), value)


@unittest.skipUnless(builds_base.DATABASE, 'TULDOK_DATABASE_URL is not set; database tests need a disposable cluster.')
class CatalogMode(unittest.TestCase):

    def test_project_operations_are_unavailable(self):
        from app import Dataset, make_handler
        from auth_helpers import ExplicitOwnerFixture
        with tempfile.TemporaryDirectory() as directory:
            dataset = Dataset(Path(directory) / 'catalog')
            try:
                owner = ExplicitOwnerFixture.bootstrap(dataset)
                server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(dataset))
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    request = Request(f'http://127.0.0.1:{server.server_port}/api/project/summary', data=b'{}', headers={
                        'Authorization': 'Bearer ' + owner.token, 'Content-Type': 'application/json',
                        agent_api.CONTRACT_HEADER: agent_api.selected_header('project.summary')})
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(request, timeout=30)
                    self.assertEqual(caught.exception.code, 409)
                    self.assertEqual(json.loads(caught.exception.read()),
                                     {'error': 'Start Tuldok with --project-folder to use this.', 'code': 'unavailable'})
                    request = Request(f'http://127.0.0.1:{server.server_port}/api/agent/capabilities',
                                      headers={'Authorization': 'Bearer ' + owner.token})
                    with urlopen(request, timeout=30) as response:
                        listed = json.loads(response.read())
                    self.assertFalse([item for item in listed['operations'] if item['id'].startswith('project.')])
                    for path in (*DECISION_FILES, *DECISION_UNLISTED):
                        with self.subTest(path=path):
                            with self.assertRaises(HTTPError) as unserved:
                                urlopen(Request(f'http://127.0.0.1:{server.server_port}' + path,
                                                headers={'Authorization': 'Bearer ' + owner.token}), timeout=30)
                            self.assertEqual(unserved.exception.code, 404)
                            with unserved.exception as response:
                                self.assertEqual(json.loads(response.read()), {'error': 'Not found.'})
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(5)
            finally:
                dataset.close()


if __name__ == '__main__':
    unittest.main()
