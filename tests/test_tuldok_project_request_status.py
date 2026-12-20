"""PostgreSQL request-status acceptance with synthetic rows only; no projects run."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
import uuid

from psycopg.types.json import Jsonb

from tuldok_project import build_requests, builds, store, v1
import test_tuldok_project_builds as build_fixture

ID = '1' * 32
OTHER = '2' * 32
PLAN = 'a' * 32
OTHER_PLAN = 'b' * 32
MARKER = 'synthetic-private-selection'


@unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Test PostgreSQL is not configured')
class RequestStatus(build_fixture.BuildCase):
    def setUp(self):
        super().setUp()
        with self.opened() as project:
            for request in (ID, OTHER):
                project._execute(
                    """INSERT INTO {schema}.build_requests
                              (id,state,targets,every,scratch,covers,covers_sha256,requested_at,requested_by,problem)
                       VALUES (%s,'awaiting-approval',%s,false,false,%s,'',now(),%s,%s)""",
                    (request, Jsonb([]), Jsonb({}), Jsonb({}), MARKER))

    @staticmethod
    def _run(project, run, plan, age, state, exit_status):
        project._execute(
            """INSERT INTO {schema}.runs
                      (id,reference,subject,plan_id,state,scratch,commit,definition,inputs,
                       argv,env,directory,queued_at,exit_status)
               VALUES (%s,'steps/same','',%s,%s,false,'',%s,%s,%s,%s,%s,
                       TIMESTAMPTZ '2000-01-01 00:00:00+00' + (%s::integer * interval '1 second'),%s)""",
            (run, plan, state, '{}', Jsonb({}), Jsonb([MARKER]), Jsonb({'DATA': MARKER}), MARKER, age, exit_status))

    def test_same_exact_id_through_lifecycle_and_unattached_run(self):
        from tuldok_project.service import Service

        actor = {'kind': 'agent', 'scopes': ['inspect']}
        with v1.Project(self.folder) as client:
            client._actor = actor
            with (patch.object(Service, '_open', side_effect=AssertionError('reopen/sync')),
                  patch.object(builds, 'reap_orphans', side_effect=AssertionError('reap'))):
                def observe(state, runs=(), *, ended=False, cancelled=False):
                    result = client.request_status(ID)
                    self.assertEqual(result, dict(project_id=self.project_id, id=ID, state=state, ended=ended,
                                                  cancel_requested=cancelled, runs=list(runs), runs_truncated=False))
                    self.assertNotIn(MARKER, json.dumps(result))

                observe('awaiting-approval')
                with self.opened() as project:
                    project._execute("""UPDATE {schema}.build_requests SET state='queued' WHERE id=%s""", (ID,))
                observe('queued')
                watched, unrelated = f'{3:032x}', f'{4:032x}'
                with self.opened() as project:
                    project._execute("""UPDATE {schema}.build_requests SET state='running' WHERE id=%s""", (ID,))
                    project._execute("""UPDATE {schema}.build_requests SET state='running', plan_id=%s
                                         WHERE id=%s""", (OTHER_PLAN, OTHER))
                    self._run(project, watched, PLAN, 0, 'running', None)
                    self._run(project, unrelated, OTHER_PLAN, 1, 'running', None)
                observe('running')  # A matching step name proves nothing before the plan link.
                with self.opened() as project:
                    project._execute("""UPDATE {schema}.build_requests SET plan_id=%s WHERE id=%s""", (PLAN, ID))
                observe('running', [dict(id=watched, state='running', exit_status=None)])
                self.assertEqual(client.request_status(OTHER)['runs'],
                                 [dict(id=unrelated, state='running', exit_status=None)])
                with self.opened() as project:
                    project._execute("""UPDATE {schema}.runs SET state='failed',exit_status=7 WHERE id=%s""",
                                     (watched,))
                    project._execute("""UPDATE {schema}.build_requests SET state='failed',cancel_requested=true
                                         WHERE id=%s""", (ID,))
                observe('failed', [dict(id=watched, state='failed', exit_status=7)], ended=True, cancelled=True)

            operation = 'build_request_status'
            with patch.object(build_requests, '_connect', side_effect=AssertionError('query started')):
                for args, scopes, code in (({'request': ID}, [], 'forbidden'),
                                           ({'request': ID[:6]}, ['inspect'], 'invalid'),
                                           ({'request': ID + '\n'}, ['inspect'], 'invalid'),
                                           ({'request': ID, 'project_id': '0' * 32}, ['inspect'], 'invalid')):
                    with self.subTest(args=args, scopes=scopes), self.assertRaises(v1.Error) as refused:
                        client._service.call(operation, args, {**actor, 'scopes': scopes})
                    self.assertEqual(refused.exception.code, code)
            with self.assertRaises(v1.Error) as missing:
                client.request_status('0' * 32)
            self.assertEqual(missing.exception.code, 'not-found')

    def test_cap_newest_first_deterministic_ties_and_unknown_states_refused(self):
        with self.opened() as project:
            project._execute("""UPDATE {schema}.build_requests SET state='succeeded',plan_id=%s WHERE id=%s""",
                             (PLAN, ID))
            for i in range(37):
                self._run(project, f'{100+i:032x}', PLAN, i // 2, 'succeeded', 0)
            self._run(project, f'{200:032x}', OTHER_PLAN, 99, 'running', None)
        expected = sorted(range(37), key=lambda i: (-(i // 2), i))[:32]
        answer = build_requests.status(self.project_id, ID)
        self.assertTrue(answer['ended'])
        self.assertTrue(answer['runs_truncated'])
        self.assertEqual([row['id'] for row in answer['runs']], [f'{100+i:032x}' for i in expected])
        with self.opened() as project:
            project._execute("""UPDATE {schema}.runs SET state=%s WHERE id=%s""", (MARKER, answer['runs'][0]['id']))
        with self.assertRaises(v1.Error) as unknown:
            build_requests.status(self.project_id, ID)
        self.assertEqual(unknown.exception.code, 'unavailable')
        self.assertNotIn(MARKER, str(unknown.exception))

    def test_cli_and_service_remain_bound_without_admission(self):
        other_id = uuid.uuid4().hex
        other_folder = self.temporary / 'separate-project'
        v1.initialize(other_folder, 'Separate project', code_root='.')
        manifest_path = other_folder / 'tuldok.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        manifest['id'] = other_id
        manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
        self.addCleanup(store.drop_project, other_id)
        with store.open_project(other_folder):
            pass
        with v1.Project(self.folder) as client:
            expected = client.request_status(ID)
            # Invalid definition proves status does not reopen/sync the project.
            (self.folder / 'steps' / 'gpu-one.json').write_text('invalid', encoding='utf-8')
            result = subprocess.run([sys.executable, '-m', 'tuldok_project', 'request', str(self.folder),
                                     ID, '--status-only', '--json'], cwd=Path(__file__).resolve().parents[1],
                                    capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), expected)
            primary = self.folder / 'tuldok.json'
            text = primary.read_text(encoding='utf-8')
            try:
                primary.write_text(json.dumps({**json.loads(text), 'id': other_id}), encoding='utf-8')
                self.assertEqual(client.request_status(ID), expected)
            finally:
                primary.write_text(text, encoding='utf-8')
        with self.assertRaises(v1.Error) as unavailable:
            build_requests.status(other_id, ID)
        self.assertEqual(unavailable.exception.code, 'not-found')
