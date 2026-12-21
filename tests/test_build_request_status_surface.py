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


class PendingRequestPreviewText(unittest.TestCase):
    WARNING = ('This preview does not confirm that the selected code paths are clean. '
               'Tuldok checks them before starting a committed build.')

    def setUp(self):
        self.target = 'steps/validate'
        self.after = {
            'id': ID, 'state': 'awaiting-approval', 'targets': [self.target], 'every': False,
            'scratch': False, 'covers': {'commit': 'b' * 40, 'scratch': False,
                                        'steps': [dict(reference=self.target, subjects=[])]},
            'preview_problem': None, 'problem': None, 'recovery': None, 'runs': [], 'cancel_requested': False,
            'preview': {
                'targets': [self.target], 'every': False, 'buildable': True, 'blocked_targets': [],
                'counts': {'build': 1, 'set-up': 0, 'blocked': 0, 'ready': 0, 'built': 0},
                'notes': [], 'gpu_steps': 0, 'disk_gb': 0, 'disk_unknown': 1, 'wall_hours': 0, 'wall_unknown': 1,
                'steps': [dict(number=1, action='build', kind='step', state='not-built', reference=self.target,
                               command=['python', 'inert.py'], inputs={}, environment=None,
                               resources={'gpu': False, 'disk_gb': None, 'wall_hours': None})],
            },
        }

    def run_request(self, answer, *flags, render=cli._print_request_preview):
        args = cli._parser().parse_args(['request', 'PROJECT', ID, *flags])
        with (patch.object(v1, 'Project') as project,
              patch.object(v1, 'review_request', return_value=answer) as owner,
              patch.object(cli, '_print_request_preview', side_effect=render) as rendered,
              patch.dict(sys.modules, {'tuldok_project.store': RequestStatusSurface._store_module()}),
              redirect_stdout(io.StringIO()) as output):
            client = project.return_value.__enter__.return_value
            client.status.return_value = answer
            client.wait.return_value = answer
            self.assertEqual(cli._request(args, 'synthetic'), 0)
        if '--experiment' in flags:
            owner.assert_called_once_with('PROJECT', ID, dsn='synthetic')
            project.assert_not_called()
        elif '--wait' in flags:
            client.wait.assert_called_once_with(ID, seconds=1)
            client.status.assert_not_called()
        else:
            client.status.assert_called_once_with(ID, preview='--preview' in flags)
            client.wait.assert_not_called()
        if '--json' in flags:
            rendered.assert_not_called()
        else:
            rendered.assert_called_once_with(answer)
        return output.getvalue()

    def test_explicit_matching_committed_human_previews_state_the_limit_before_work(self):
        for mode, revision in (('--preview', 'b' * 40), ('--experiment', 'c' * 64)):
            with self.subTest(mode=mode, revision_length=len(revision)):
                answer = dict(self.after, covers=dict(self.after['covers'], commit=revision))
                output = self.run_request(answer, mode)
                self.assertIn('steps/validate can be built.', output)
                self.assertLess(output.index('can be built.'), output.index(self.WARNING))
                self.assertEqual(json.loads(self.run_request(answer, mode, '--json')), answer)

    def test_sweep_with_a_ready_environment_and_a_planned_build_keeps_the_advisory(self):
        target = 'sweeps/validate'
        base = self.after
        plan = base['preview']
        sweep = dict(plan['steps'][0], reference=target, number=2, kind='sweep', recipe='recipes/candidate')
        ready = dict(number=1, action='ready', kind='environment', state='ready',
                     reference='environments/test-python', inputs={}, environment=None)
        answer = dict(base, targets=[target], covers=dict(base['covers'], steps=[dict(reference=target, subjects=[])]),
                      preview=dict(plan, targets=[target], sweep=target, steps=[ready, sweep],
                                   counts=dict(plan['counts'], ready=1)))
        output = self.run_request(answer, '--preview')
        self.assertIn('sweeps/validate can be built.', ' '.join(output.split()))
        self.assertEqual(output.count(self.WARNING), 1)

    def test_renderer_failure_or_inconsistent_plan_does_not_emit_advisory(self):
        answer = self.after
        preview = answer['preview']
        row = preview['steps'][0]
        counters = preview['counts']
        malformed = [
            dict(preview, steps=[row, dict(row, number=2, action='surprise', reference='steps/other')]),
            dict(preview, steps=[row, dict(row, number=2, action='ready', reference='steps/other')]),
            dict(preview, steps=[row, dict(row, number=2, action='ready', reference=row['reference'])],
                 counts=dict(counters, ready=1)),
            dict(preview, counts=dict(counters, ready=True)),
            dict(preview, counts=dict(counters, ready=1)),
            dict(preview, counts=dict(counters, unexpected=0)),
        ]
        for pasted in malformed:
            with self.subTest(preview=pasted):
                self.assertNotIn(self.WARNING, self.run_request(dict(answer, preview=pasted), '--preview'))
        # Keep legacy render failure behavior but never emit a stamp before rendering succeeds.
        args = cli._parser().parse_args(['request', 'PROJECT', ID, '--preview'])
        incomplete = dict(row)
        incomplete.pop('command')
        incomplete.pop('resources')
        with patch.object(v1, 'Project') as project, redirect_stdout(io.StringIO()) as output:
            project.return_value.__enter__.return_value.status.return_value = dict(
                answer, preview=dict(preview, steps=[incomplete]))
            with self.assertRaises(KeyError):
                cli._request(args, 'synthetic')
        self.assertNotIn(self.WARNING, output.getvalue())

    def test_message_does_not_change_default_wait_and_refusal_or_claim_invalid_payload(self):
        before = self.after
        for mode in ((), ('--wait', '1')):
            self.assertNotIn(self.WARNING, self.run_request(before, *mode))
        refusal = dict(before, preview=None, preview_problem='The commit changed after review.')
        self.assertEqual(self.run_request(refusal, '--preview'),
                         ID + ' awaiting-approval steps/validate\nThe commit changed after review.\n')
        invalid = [
            dict(before, state='cancelled'),
            dict(before, ended=True),
            {k: v for k, v in before.items() if k != 'preview_problem'},
            *(dict(before, preview_problem=value) for value in ('Unavailable', '', False)),
            dict(before, scratch=True),
            dict(before, covers=None),
            *(dict(before, covers=dict(before['covers'], scratch=value)) for value in (True, 0, None)),
            *(dict(before, covers=dict(before['covers'], commit=value))
              for value in (None, 123, 'b' * 39, 'B' * 40, 'b' * 40 + '\n')),
            *(dict(before, preview=dict(before['preview'], counts={'build': value}))
              for value in (0, -1, True, 1.0, '1', None)),
            dict(before, preview=dict(before['preview'], counts=None)),
            *(dict(before, preview=dict(before['preview'], scratch=value)) for value in (True, 0, None, 'false')),
            *(dict(before, preview=dict(before['preview'], notes=value)) for value in ('notes', [0], None)),
            *(dict(before, preview=dict(before['preview'], steps=value)) for value in ([], None, [0])),
            dict(before, preview=dict(before['preview'], counts={'build': 2})),
            dict(before, preview=dict(before['preview'], steps=[dict(action='built', reference=self.target)])),
            dict(before, covers=dict(before['covers'], steps=[dict(reference='steps/unselected', subjects=[])])),
        ]
        for answer in invalid:
            with self.subTest(answer=answer):
                self.assertNotIn(self.WARNING, self.run_request(answer, '--preview', render=lambda _: None))

    def run_interactive_approval(self, answer, *, yes=False, stdin=None):
        driver = ModuleType('psycopg')
        driver.Error = type('DriverError', (Exception,), {})
        metadata = ModuleType('metadata')
        metadata.StorageError = type('StorageError', (Exception,), {})
        project = object()
        requested = ID[:8]
        show = Mock(return_value=answer)
        approve = Mock(side_effect=v1.Error('Proof fixture: the approval recheck refused stale coverage.', 'stale'))
        modules = {'psycopg': driver, 'metadata': metadata,
                   'tuldok_project.store': RequestStatusSurface._store_module()}
        visits = []

        def decide(arguments, dsn, operation, callback, *, record_done=True):
            self.assertEqual((arguments.request, dsn, operation), (requested, 'fixture-profile', 'approve_build'))
            visits.append(record_done)
            return callback(project)

        flags = ['--yes'] if yes else []
        with (patch('tuldok_project.build_requests', SimpleNamespace(show=show, approve=approve), create=True),
              patch.dict(sys.modules, modules), patch.object(cli, '_decided', side_effect=decide),
              patch('sys.stdin', stdin if stdin is not None else Mock(readline=Mock(side_effect=AssertionError('prompted')))),
              redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as failure):
            status = cli.main(['approve', 'PROJECT', requested, '--database-url', 'fixture-profile', *flags])
        show.assert_called_once_with(project, requested, preview=not yes)
        if yes:
            self.assertEqual(visits, [False, True])
            approve.assert_called_once_with(project, ID, actor=cli.COMMAND_LINE)
        else:
            self.assertEqual(visits, [False])
            approve.assert_not_called()
        return status, output.getvalue(), failure.getvalue()

    def test_stale_interactive_approval_stops_before_prompt_without_a_decision(self):
        before = dict(self.after, requested_by={'kind': 'agent', 'label': 'Fixture'}, requested_at=None,
                      covers=dict(self.after['covers'], definitions={self.target: 'c' * 64},
                                  products={'steps/data': 'd' * 32}))
        for problem in ('The commit changed after review.', 'The reused input changed after review.'):
            with self.subTest(problem=problem):
                stale = dict(before, preview=None, preview_problem=problem)
                status, out, err = self.run_interactive_approval(stale)
                self.assertEqual(status, 2)
                self.assertIn(f'Build request {ID}, awaiting-approval', out)
                self.assertIn(problem, out)
                self.assertNotIn('Approve this?', out + err)
                self.assertEqual(err, 'No approval was attempted. Review a fresh plan for the recorded scope '
                                      'before deciding whether to request work.\n')
                self.assertEqual(stale['state'], 'awaiting-approval')

        status, out, err = self.run_interactive_approval(before, stdin=io.StringIO('n\n'))
        self.assertEqual((status, err), (1, ''))
        self.assertTrue(out.endswith('Approve this? [y/N] \nNothing was approved.\n'))

        by_flag = {key: value for key, value in before.items() if key not in ('preview', 'preview_problem')}
        status, out, err = self.run_interactive_approval(by_flag, yes=True)
        self.assertEqual(status, 1)
        self.assertNotIn('Approve this?', out + err)
        self.assertIn('approval recheck refused stale coverage', err)
