"""Public request-status selectors and projection, without a database connection."""
import ast
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import re
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import agent_api
from tuldok_project import __main__ as cli, operations, v1


ID = '1' * 32
PROJECT = '2' * 32
ROOT = Path(__file__).resolve().parents[1]


class RequestStatusSurface(unittest.TestCase):
    def test_registry_is_inspect_only_with_full_id_and_legacy_contracts_unchanged(self):
        name = 'project.build_request_status'
        contract = agent_api.contract(name)
        self.assertEqual((contract['authority'], contract['scopes'], contract['effects'], contract['retry']),
                         ('agent', ['inspect'], 'read', 'read'))
        offered = agent_api.capabilities(PROJECT, profile='project_folder')
        self.assertEqual(agent_api.negotiate(offered, PROJECT)[name], 1)
        self.assertEqual(v1.capabilities()['operations']['build_request_status']['result_keys'],
                         list(operations.by_name('build_request_status').result))
        self.assertEqual(set(contract['input_schema']['properties']), {'request'})
        self.assertFalse(contract['input_schema']['additionalProperties'])
        for bare, expected in {
            'build_request': 'ed35852953a57323a1c7e02156279d56be2f394db7e280e6833eadab5af67f60',
            'wait_build': '5e26136aa4c19fae310a04407b2c2c77f9b37eead739da477e6eb78f81507962',
            'build_requests': 'ef523dafbe20cf1de2340c7c9796a5a32c4db2f2c998bce14553fa8232b20ccb',
        }.items():
            self.assertEqual(agent_api.contract('project.' + bare)['sha256'], expected)

    def test_sdk_status_passes_only_exact_id_to_new_operation(self):
        client = v1.Project.__new__(v1.Project)
        client.call = Mock(return_value={'state': 'queued'})
        self.assertEqual(client.request_status(ID), {'state': 'queued'})
        client.call.assert_called_once_with('build_request_status', request=ID)

    def test_local_status_does_not_open_or_synchronize_project(self):
        answer = dict(project_id=PROJECT, id=ID, state='failed', ended=True, cancel_requested=False,
                      runs=[dict(id='3' * 32, state='failed', exit_status=9)], runs_truncated=True)
        status = Mock(return_value=answer)
        module = SimpleNamespace(status=status)
        for flags in (['--json'], []):
            args = cli._parser().parse_args(['request', 'MANIFEST', ID, '--status-only', *flags])
            output = io.StringIO()
            with (patch('tuldok_project.build_requests', module, create=True),
                  patch.dict(sys.modules, {'tuldok_project.store': self._store_module()}),
                  patch.object(v1, '_checkout', return_value=('/synthetic/redacted', PROJECT)) as checkout,
                  patch.object(v1.Project, '__init__', side_effect=AssertionError('project sync')),
                  redirect_stdout(output)):
                self.assertEqual(cli._request_status(args, 'configured-local'), 0)
            checkout.assert_called_once_with('MANIFEST')
            self.assertNotIn('/synthetic/redacted', output.getvalue())
            if flags:
                self.assertEqual(json.loads(output.getvalue()), answer)
            else:
                self.assertIn(ID + ' failed', output.getvalue())
                self.assertIn('exit status 9', output.getvalue())
                self.assertIn('Only the newest 32 runs', output.getvalue())
        self.assertEqual(status.call_count, 2)
        status.assert_called_with(PROJECT, ID, dsn='configured-local')

    @staticmethod
    def _store_module():
        # DB modules are optional on this test runner; use the actual store ID rule.
        source = (ROOT / 'tuldok_project' / 'store.py').read_text(encoding='utf-8')
        rule = re.search(r'^PROJECT_ID = re\.compile\((.*)\)$', source, re.M)
        assert rule
        store_module = ModuleType('tuldok_project.store')
        store_module.PROJECT_ID = re.compile(ast.literal_eval(rule.group(1)))
        store_module.ProjectError = v1.Error
        return store_module

    def _status_cli_refusal(self, project_id, status):
        driver = ModuleType('psycopg')
        driver.Error = type('DriverError', (Exception,), {})
        metadata = ModuleType('metadata')
        metadata.StorageError = type('StorageError', (Exception,), {})
        with (patch('tuldok_project.build_requests', SimpleNamespace(status=status), create=True),
              patch.dict(sys.modules, {'psycopg': driver, 'metadata': metadata,
                                       'tuldok_project.store': self._store_module()}),
              patch.object(v1, '_checkout', return_value=('/synthetic/private-folder', project_id)),
              redirect_stderr(io.StringIO()) as failure, redirect_stdout(io.StringIO()) as output):
            self.assertEqual(cli.main(['request', 'MANIFEST', ID, '--status-only', '--json',
                                       '--database-url', 'synthetic-dsn']), 1)
        self.assertEqual(output.getvalue(), '')
        return failure.getvalue()

    def test_status_cli_refuses_legacy_manifest_newline_before_store_call(self):
        status = Mock(side_effect=AssertionError('store helper reached'))
        self.assertEqual(self._status_cli_refusal(PROJECT + '\n', status),
                         'Choose a project with a valid manifest and an exact project ID.\n')
        status.assert_not_called()

    def test_status_cli_hides_db_refusal_text_and_fields(self):
        marker = '/synthetic/private-folder'
        status = Mock(side_effect=v1.Error(marker, 'unavailable', references=[marker], files=[marker]))
        self.assertEqual(self._status_cli_refusal(PROJECT, status),
                         'Request status is unavailable. Check the configured local project profile.\n')
        status.assert_called_once_with(PROJECT, ID, dsn='synthetic-dsn')

    def test_cli_rejects_non_exact_id_before_driver_or_manifest_and_modes_are_exclusive(self):
        for request in ('deadbe', 'A' * 32, ID + '\n', ID + '0', '/synthetic/private-id'):
            with self.subTest(request=request):
                output = io.StringIO()
                with patch.object(v1, '_checkout', side_effect=AssertionError('manifest lookup')), redirect_stderr(output):
                    self.assertEqual(cli.main(['request', 'MANIFEST', request, '--status-only']), 2)
                self.assertEqual(output.getvalue(),
                                 'Use the full lowercase build request ID returned by submission.\n')
        for flags in (['--preview'], ['--experiment'], ['--wait', '2']):
            with self.subTest(flags=flags), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                cli._parser().parse_args(['request', 'MANIFEST', ID, '--status-only', *flags])
            self.assertEqual(error.exception.code, 2)

    def test_cli_profile_preflight_never_prints_a_supplied_folder_or_dsn(self):
        env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
        env.pop('TULDOK_DATABASE_URL', None)
        result = subprocess.run([sys.executable, '-m', 'tuldok_project', 'request', '/synthetic/private-folder',
                                 ID, '--status-only', '--json'], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(result.stdout)
        self.assertIn('No database is set', result.stderr)
        self.assertNotIn('/synthetic/private-folder', result.stderr)
