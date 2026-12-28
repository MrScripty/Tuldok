"""Build requests and their worker (spec-m7.md, section 4), execute's expect and stop, and the three commands.

Everything needs a database and runs only when TULDOK_DATABASE_URL names a
disposable cluster. Each test starts from test_tuldok_project_builds.BuildCase
(a Git-committed copy of the buildable fixture with its environment connected,
dropped afterwards) and opens the project with builds.opened, which waits
while the worker has it open for a moment. The worker looks every 0.1 s here
instead of every second. A build that must still be running when the test
acts holds datasets/numbers through the fixture's BUILDABLE_HOLD hook, set in
the definition's run.env so the worker's build sees it; every test touches
the release file and stops what any run of the project left behind. The
commands are the fixture's stand-in scripts; no GPU is used.
"""
import ast
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tuldok_project import activity, build_requests, builds, launcher, local, service as service_module  # noqa: E402
from tuldok_project.service import Service  # noqa: E402
from tuldok_project.store import ProjectError  # noqa: E402
import test_tuldok_project_builds as builds_base  # noqa: E402

REPOSITORY = Path(__file__).resolve().parents[1]
ALL_SCOPES = ['admin', 'approve-execution', 'approve-review', 'cancel', 'edit', 'execute', 'expose-holdout',
              'freeze', 'inspect']
OWNER = {'actor_id': 'owner-1', 'kind': 'owner', 'label': 'The owner', 'scopes': ALL_SCOPES}
AGENT = {'actor_id': 'agent-1', 'kind': 'agent', 'label': 'An agent', 'scopes': ['inspect', 'execute', 'cancel']}
SCORE = {'targets': ['benchmarks/score']}
ENDED = ('succeeded', 'failed', 'cancelled', 'declined', 'expired')


class RequestCase(builds_base.BuildCase):
    """BuildCase with services, a quick worker and a hold directory."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(service_module, 'POLL_SECONDS', 0.1)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.hold = self.temporary / 'hold'
        self.hold.mkdir()
        self.addCleanup(self.stop_everything)   # runs after every service is closed

    def stop_everything(self):
        (self.hold / 'release').touch()
        try:
            with builds.opened(self.folder) as project:
                run_ids = [row[0] for row in project._execute('SELECT id FROM {schema}.runs').fetchall()]
        except Exception:  # the folder may not open; nothing is then known of its runs
            run_ids = []
        for run_id in run_ids:
            launcher.stop_strays(run_id)

    def opened(self):
        return builds.opened(self.folder)

    def service(self, start=True):
        made = Service(self.folder)
        self.addCleanup(made.close)
        if start:
            made.start()
        return made

    def call(self, service, name, arguments, actor=OWNER):
        result = service.call(name, arguments, actor)
        json.dumps(result, allow_nan=False)
        return result

    def refused(self, service, name, arguments, actor=OWNER):
        with self.assertRaises(ProjectError) as caught:
            service.call(name, arguments, actor)
        return caught.exception

    def shown(self, request_id):
        with self.opened() as project:
            return build_requests.show(project, request_id)

    def wait_for(self, request_id, states=ENDED, seconds=60):
        deadline = time.monotonic() + seconds
        while True:
            shown = self.shown(request_id)
            if shown['state'] in states:
                return shown
            self.assertLess(time.monotonic(), deadline, f'request still {shown["state"]}')
            time.sleep(0.05)

    def wait_until(self, condition, seconds=30):
        deadline = time.monotonic() + seconds
        while not condition():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.05)

    def hold_numbers(self):
        """Make datasets/numbers wait for the release file (saved to the folder, so a request covers it)."""
        self.edit('datasets/numbers', lambda document: document['run']['env'].update(
            BUILDABLE_HOLD=f'make_data:{self.hold}'))

    def activity(self):
        with self.opened() as project:
            return activity.items(project._connection, project.schema, 0, 500)['items']


class Requesting(RequestCase):

    def test_required_local_arguments_are_visible_before_asking_for_work(self):
        target = 'steps/gpu-one'
        selection = dict(targets=[target])

        def require_data(doc):
            doc['run']['command'].append('{env.DATA}')
            doc['run']['local_inputs'] = {'DATA': 'file:' + '0' * 64}

        self.edit(target, require_data)
        self.commit('A command needs local data.')
        served = self.service(start=False)
        with mock.patch.dict(os.environ, DATA=str(self.root)), \
                mock.patch('tuldok_project.local_inputs._identity', side_effect=AssertionError):
            plan = self.call(served, 'plan', selection)
            self.assertIn('--env DATA', plan.get('request_problem', ''))
            self.assertNotIn(str(self.root), plan['request_problem'])
            for actor in (AGENT, OWNER):
                error = self.refused(served, 'request_build', dict(selection, review=plan['review']), actor=actor)
                self.assertEqual((error.code, str(error)), ('not-ready', plan['request_problem']))
        with self.opened() as project:
            self.assertEqual(build_requests.listing(project), [])
        self.assertEqual(self.runs(), [])

    def test_request_cannot_store_a_new_commit_after_matching_the_review(self):
        from tuldok_project import plan

        served = self.service(start=False)
        before = self.call(served, 'plan', SCORE)
        previous = subprocess.check_output(['git', '-C', self.root, 'rev-parse', 'HEAD'], text=True).strip()
        check = plan.require_unblocked

        def change_checkout(made):
            check(made)
            self.write_code('hold.py', 'raise AssertionError("never approved")')
            self.commit('Change the checkout during the request.')

        with mock.patch.object(plan, 'require_unblocked', side_effect=change_checkout):
            asked = self.call(served, 'request_build', dict(SCORE, review=before['review']), actor=AGENT)
        self.assertEqual(asked['covers']['commit'], previous)
        self.assertEqual(self.refused(served, 'approve_build', {'request': asked['id']}).code, 'stale')
        self.assertEqual(self.shown(asked['id'])['state'], 'declined')
        self.assertEqual(self.runs(), [])

    def test_scratch_preview_keeps_its_working_file_scope(self):
        served = self.service(start=False)
        asked = self.call(served, 'request_build', dict(SCORE, scratch=True, defer=True))
        shown = self.call(served, 'build_request', dict(request=asked['id'], preview=True))
        self.assertIsNone(shown['covers']['commit'])
        self.assertIn('Using working files', ' '.join(shown['preview']['notes']))
        self.assertEqual(self.call(served, 'decline_build', dict(request=asked['id']))['state'], 'declined')
        self.assertEqual(self.runs(), [])

    def test_preview_is_explicit_and_cannot_decide_the_request(self):
        served = self.service(start=False)
        asked = self.call(served, 'request_build', SCORE, actor=AGENT)
        query = dict(request=asked['id'], preview=True)
        with mock.patch.object(build_requests, 'covers', wraps=build_requests.covers) as coverage, \
                mock.patch.object(build_requests, 'bind_external', side_effect=AssertionError):
            self.assertNotIn('preview', self.shown(asked['id']))
            self.assertEqual(coverage.call_count, 0)
            proposal = self.call(served, 'build_request', query, actor=AGENT)
            self.assertEqual(coverage.call_count, 1)
            self.assertIsNone(proposal['preview_problem'])
            self.assertNotIn('review', proposal['preview'])
            self.assertEqual(proposal['preview']['steps'][-1]['limits']['disk_bytes'], 50_000_000_000)
            self.assertEqual(self.refused(served, 'approve_build', {'request': asked['id']}, AGENT).code, 'forbidden')
            self.edit('recipes/fit-a', lambda doc: doc['run'].update(resources={'disk_gb': 0.25}))
            stale = self.call(served, 'build_request', query)
            self.assertIsNone(stale['preview'])
            self.assertIn('recipes/fit-a', stale['preview_problem'])
            self.assertEqual(coverage.call_count, 2)
            self.assertEqual(self.shown(asked['id'])['state'], 'awaiting-approval')
        self.assertEqual(self.refused(served, 'approve_build', {'request': asked['id']}).code, 'stale')
        ended = self.call(served, 'build_request', query)
        self.assertEqual(ended['state'], 'declined')
        self.assertIsNone(ended['preview'])
        self.assertIn('declined', ended['preview_problem'])
        self.assertEqual(self.runs(), [])

    def test_one_coverage_per_submission_approval_and_worker_pickup(self):
        served = self.service(start=False)
        selection = dict(targets=['steps/gpu-two', 'steps/gpu-one'], recover=True)
        made = self.call(served, 'plan', selection)
        with mock.patch.object(build_requests, 'covers', wraps=build_requests.covers) as coverage:
            asked = self.call(served, 'request_build', dict(selection, review=made['review']), actor=AGENT)
            counts = [coverage.call_count]
            self.call(served, 'approve_build', {'request': asked['id']})
            counts.append(coverage.call_count)
            with self.opened() as project:
                taken, _ = build_requests.take(project)
                self.assertEqual(taken['covers'], asked['covers'])
                build_requests.finish(project, taken['id'], problem='Stop after inspection.')
            counts.append(coverage.call_count)
        self.assertEqual(counts, [1, 2, 3])
        self.assertEqual(build_requests.covers_sha256(asked['covers']), made['review'])

    def test_request_snapshots_keep_existing_scope_and_scratch_format(self):
        from tuldok_project import plan

        with self.opened() as project:
            for targets, every in [([], True), (['steps/gpu-one'], False)]:
                for scratch in (True, False):
                    made = plan.review(project, targets, every=every, working_files=scratch)
                    expected = build_requests.covers(project, made, targets, every=every, scratch=scratch)
                    token = made['review']
                    actual = build_requests._request_coverage(project, made, targets, every=every,
                                                              scratch=scratch, review=token)
                    self.assertEqual(actual, expected)
                    self.assertEqual(build_requests.covers_sha256(made.review), token)

    def test_competing_edits_in_worktrees_preserve_a_running_build(self):
        self.hold_numbers()
        served = self.service()
        request = self.call(served, 'request_build', SCORE)
        self.wait_until(lambda: (self.hold / 'started').exists())
        try:
            for name in ('first', 'second'):
                draft = self.temporary / name
                self.git('worktree', 'add', '-b', name, str(draft), request['covers']['commit'])
                (draft / 'code' / 'variant.py').write_text(f'variant = "{name}"\n')
                self.git('-C', str(draft), 'add', 'code/variant.py')
                self.git('-C', str(draft), 'commit', '-m', name)
            self.assertFalse((self.code / 'variant.py').exists())
        finally:
            (self.hold / 'release').touch()
        done = self.wait_for(request['id'])
        self.assertEqual(done['state'], 'succeeded', done['problem'])
        self.assertEqual({row['commit'] for row in self.runs()}, {request['covers']['commit']})
        self.assertEqual(self.call(served, 'plan', SCORE)['counts']['build'], 0)

    def test_an_owners_request_runs_through_a_started_service(self):
        served = self.service()
        self.assertEqual(self.call(served, 'summary', {})['worker'], 'running')
        asked = self.call(served, 'request_build', SCORE)
        self.assertEqual(tuple(asked), tuple(service_module.operations.REQUEST))
        self.assertEqual((asked['state'], asked['decided_by'], asked['requested_by']),
                         ('queued', {'actor_id': 'owner-1', 'kind': 'owner', 'label': 'The owner'},
                          {'actor_id': 'owner-1', 'kind': 'owner', 'label': 'The owner'}))
        covers = asked['covers']
        commit = subprocess.run(['git', '-C', str(self.root), 'rev-parse', 'HEAD'], capture_output=True, text=True,
                                check=True).stdout.strip()
        self.assertEqual((covers['targets'], covers['every'], covers['scratch'], covers['commit']),
                         (['benchmarks/score'], False, False, commit))
        self.assertEqual(covers['steps'], [{'reference': 'datasets/numbers', 'subjects': []},
                                           {'reference': 'recipes/fit-a', 'subjects': []},
                                           {'reference': 'benchmarks/score', 'subjects': ['fit-a', 'zero']}])
        self.assertEqual(sorted(covers['definitions']), ['benchmarks/score', 'datasets/numbers',
                                                         'environments/test-python', 'recipes/fit-a'])
        text = (self.folder / 'recipes' / 'fit-a.json').read_text(encoding='utf-8')
        self.assertEqual(covers['definitions']['recipes/fit-a'], builds._sha256_text(text))

        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'succeeded', done['problem'])
        self.assertIsNone(done['problem'])
        self.assertIsNone(done['recovery'])
        self.assertEqual([(run['reference'], run['subject'], run['state']) for run in done['runs']],
                         [('datasets/numbers', '', 'succeeded'), ('recipes/fit-a', '', 'succeeded'),
                          ('benchmarks/score', 'fit-a', 'succeeded'), ('benchmarks/score', 'zero', 'succeeded')])
        self.assertTrue(all(run['plan_id'] == done['plan_id'] for run in done['runs']))
        self.assertEqual([item['run_id'] for item in done['result']], [run['id'] for run in done['runs']])
        self.assertEqual(len(self.products()), 4)
        self.assertIsNotNone(done['started_at'])
        self.assertIsNotNone(done['finished_at'])
        listed = self.call(served, 'build_requests', {})['requests']
        self.assertEqual([(row['id'], 'covers' in row) for row in listed], [(asked['id'], False)])
        self.assertEqual(self.call(served, 'build_request', {'request': asked['id'][:6]})['id'], asked['id'])
        self.assertEqual(self.call(served, 'build_requests', {'state': 'queued'})['requests'], [])
        rows = [(row['operation'], row['target'], row['outcome']) for row in self.activity()]
        self.assertEqual(rows, [('request_build', asked['id'], 'done')])
        self.assertEqual(self.refused(served, 'request_build', SCORE).code, 'nothing-to-build')

    def test_owner_can_save_a_request_for_review_without_starting_it(self):
        served = self.service()
        args = dict(SCORE, defer=True)
        first = self.call(served, 'request_build', args)
        self.assertEqual(first['state'], 'awaiting-approval')
        self.assertIsNone(first['decided_by'])
        self.assertEqual(first['requested_by']['kind'], 'owner')
        self.assertEqual(self.refused(served, 'approve_build', {'request': first['id']}, actor=AGENT).code,
                         'forbidden')
        refused = self.call(served, 'decline_build', {'request': first['id'], 'reason': 'Review the data'})
        self.assertEqual((refused['state'], refused['problem']), ('declined', 'Review the data'))
        self.assertEqual(self.runs(), [])
        second = self.call(served, 'request_build', args)
        self.call(served, 'approve_build', {'request': second['id']})
        self.assertEqual(self.wait_for(second['id'])['state'], 'succeeded')

    def test_an_agents_request_waits_until_approved(self):
        served = self.service()
        asked = self.call(served, 'request_build', SCORE, actor=AGENT)
        self.assertEqual((asked['state'], asked['decided_at'], asked['decided_by']), ('awaiting-approval', None, None))
        time.sleep(0.5)  # five passes of the worker
        self.assertEqual(self.shown(asked['id'])['state'], 'awaiting-approval')
        self.assertEqual(self.runs(), [])
        self.assertEqual(self.refused(served, 'approve_build', {'request': asked['id']}, actor=AGENT).code,
                         'forbidden')
        approved = self.call(served, 'approve_build', {'request': asked['id'][:8]})
        self.assertEqual((approved['state'], approved['decided_by']['kind']), ('queued', 'owner'))
        self.assertIsNone(asked['expires_at'])
        self.assertTrue(approved['expires_at'] > approved['decided_at'])
        done = self.wait_for(asked['id'])
        self.assertIsNone(done['expires_at'])
        self.assertEqual(done['state'], 'succeeded', done['problem'])
        self.assertEqual(len(done['runs']), 4)
        self.assertEqual(self.refused(served, 'approve_build', {'request': asked['id']}).code, 'not-awaiting')
        rows = [(row['operation'], row['outcome'], row['actor']['kind']) for row in self.activity()]
        self.assertEqual(rows, [('approve_build', 'not-awaiting', 'owner'), ('approve_build', 'done', 'owner'),
                                ('request_build', 'done', 'agent')])

    def test_recovery_of_an_unassessed_scratch_benchmark_needs_approval(self):
        self.assertTrue(self.build('benchmarks/score', scratch=True)['ok'])
        scratch_ids = {row['id'] for row in self.runs()}
        served = self.service()
        query = dict(benchmark='score', subject='fit-a', metric='error')
        self.assertIn('committed', self.call(served, 'inspect_cases', query)['reason'])
        self.assertEqual(self.call(served, 'plan', SCORE)['counts']['build'], 0)
        recovery = dict(SCORE, recover=True)
        made = self.call(served, 'plan', recovery)
        self.assertEqual([s['reference'] for s in made['steps'] if s['action'] == 'build'],
                         ['datasets/numbers', 'recipes/fit-a', 'benchmarks/score'])
        self.assertEqual(self.refused(served, 'request_build', dict(recovery, scratch=True)).code, 'invalid')
        asked = self.call(served, 'request_build', recovery, actor=AGENT)
        self.assertEqual(asked['state'], 'awaiting-approval')
        self.assertEqual(asked['covers']['steps'][-1]['subjects'], ['fit-a', 'zero'])
        self.assertEqual(self.refused(served, 'approve_build', {'request': asked['id']}, actor=AGENT).code,
                         'forbidden')
        self.assertEqual({row['id'] for row in self.runs()}, scratch_ids)
        self.call(served, 'approve_build', {'request': asked['id']})
        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'succeeded', done['problem'])
        self.assertEqual(len(done['runs']), 4)
        self.assertEqual({row['id'] for row in self.runs() if row['scratch']}, scratch_ids)
        lineage = self.call(served, 'inspect_cases', query)['lineage']
        self.assertEqual(len(lineage), 3)
        self.assertTrue(all(row['commit'] and row['run'] not in scratch_ids for row in lineage))
        for scope in (SCORE, recovery):
            self.assertEqual(self.call(served, 'plan', scope)['counts']['build'], 0)

    def test_decline(self):
        served = self.service()
        asked = self.call(served, 'request_build', SCORE, actor=AGENT)
        declined = self.call(served, 'decline_build', {'request': asked['id'], 'reason': 'Not now.'})
        self.assertEqual((declined['state'], declined['problem'], declined['decided_by']['actor_id']),
                         ('declined', 'Not now.', 'owner-1'))
        self.assertEqual(self.refused(served, 'decline_build', {'request': asked['id']}).code, 'not-awaiting')
        self.assertEqual(self.refused(served, 'approve_build', {'request': asked['id']}).code, 'not-awaiting')
        self.assertEqual(self.runs(), [])

    def test_approval_is_refused_when_a_definition_or_the_commit_changed(self):
        served = self.service()
        asked = self.call(served, 'request_build', SCORE, actor=AGENT)
        document = self.call(served, 'definition', {'reference': 'recipes/fit-a'})['document']
        document['title'] = 'Fit a, changed after the request'
        self.call(served, 'set_definition', {'reference': 'recipes/fit-a', 'text': json.dumps(document) + '\n'})
        refused = self.refused(served, 'approve_build', {'request': asked['id']})
        self.assertEqual(refused.code, 'stale')
        shown = self.shown(asked['id'])
        self.assertEqual(shown['state'], 'declined')
        self.assertIn('recipes/fit-a', shown['problem'])
        self.assertEqual(shown['decided_by']['kind'], 'owner')

        again = self.call(served, 'request_build', SCORE, actor=AGENT)
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# a change\n')
        self.commit('Change the code.')
        self.assertEqual(self.refused(served, 'approve_build', {'request': again['id']}).code, 'stale')
        self.assertIn('the commit', self.shown(again['id'])['problem'])
        self.assertEqual(self.runs(), [])

    def test_refusals_when_asking(self):
        served = self.service()
        self.assertEqual(self.refused(served, 'request_build', {'targets': ['recipes/none']}).code, 'not-found')
        self.edit('recipes/fit-a', lambda document: document.update(
            earlier_work={'rebuild': 'needs-work', 'reason': 'Its command needs a change.'}))
        self.assertEqual(self.refused(served, 'request_build', {'targets': ['recipes/fit-a']}).code, 'blocked')
        for _ in range(build_requests.PENDING_LIMIT):
            self.call(served, 'request_build', {'targets': ['recipes/fit-b']}, actor=AGENT)
        refused = self.refused(served, 'request_build', {'targets': ['recipes/fit-b']}, actor=AGENT)
        self.assertEqual(refused.code, 'too-many')
        self.assertEqual(len(self.call(served, 'build_requests', {'limit': 500})['requests']),
                         build_requests.PENDING_LIMIT)
        outcomes = [row['outcome'] for row in self.activity()]
        self.assertEqual((outcomes[0], outcomes[-2:]), ('too-many', ['blocked', 'not-found']))

    def test_nothing_to_build(self):
        self.build_all()
        served = self.service()
        self.assertEqual(self.refused(served, 'request_build', SCORE).code, 'nothing-to-build')
        self.assertEqual(self.refused(served, 'request_build', {'targets': []}, actor=AGENT).code, 'nothing-to-build')


class Worker(RequestCase):

    def run_across_commit(self, changed):
        target = 'steps/gpu-one'
        self.write_code('hold.py', 'import common\ncommon.before("probe")\n' +
                        (self.code / 'hold.py').read_text())

        def hold(doc):
            doc['run'].update(sources=['hold.py', 'common.py'],
                              env={'BUILDABLE_HOLD': f'probe:{self.hold}', 'BUILDABLE_HOLD_SECONDS': '0'})

        self.edit(target, hold)
        self.commit('Hold the probe until the next commit')
        served = self.service()
        asked = self.call(served, 'request_build', {'targets': [target]}, actor=AGENT)
        self.call(served, 'approve_build', {'request': asked['id']})
        self.wait_until(lambda: (self.hold / 'started').exists())
        try:
            before = self.runs(target)[0]
            self.write_code(changed, (self.code / changed).read_text() + '# revision\n')
            self.commit('Edit during a running command')
        finally:
            (self.hold / 'release').touch()
        done = self.wait_for(asked['id'])
        self.assertEqual([run['id'] for run in done['runs']], [before['id']])
        self.assertEqual(self.runs(target)[0]['commit'], before['commit'])
        return target, done

    def test_worker_keeps_approved_run_after_unrelated_commit(self):
        target, done = self.run_across_commit('train.py')
        self.assertEqual(done['state'], 'succeeded', done['problem'])
        self.assertEqual(self.plan(target)['counts']['build'], 0)

    def test_worker_refuses_changed_declared_helper_after_launch(self):
        target, done = self.run_across_commit('common.py')
        self.assertEqual(done['state'], 'failed')
        self.assertIn('common.py', done['runs'][0]['problem'])
        self.assertFalse(self.products(target))

    def test_a_queued_request_whose_covers_changed_fails(self):
        served = self.service(start=False)
        asked = self.call(served, 'request_build', SCORE)
        self.edit('datasets/numbers', lambda document: document['run']['settings'].update(count=5))
        served.start()
        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'failed')
        self.assertIn('datasets/numbers', done['problem'])
        self.assertIsNone(done['recovery']['run'])
        self.assertIn('No run', done['recovery']['message'])
        self.assertEqual(self.runs(), [])

    def test_a_changed_code_selection_cancels_the_queue_before_launch(self):
        served = self.service(start=False)
        asked = self.call(served, 'request_build', SCORE, actor=AGENT)
        self.call(served, 'approve_build', {'request': asked['id']})
        manifest = self.folder / 'tuldok.json'
        document = json.loads(manifest.read_text())
        document['code_paths'] = sorted(path.name for path in self.code.iterdir())
        manifest.write_text(json.dumps(document))
        served.start()
        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'failed')
        self.assertIn('selection', done['problem'])
        self.assertEqual(self.runs(), [])

    def test_an_approval_expires_after_an_hour(self):
        served = self.service(start=False)
        late = self.call(served, 'request_build', SCORE)
        with self.opened() as project:
            project._execute("UPDATE {schema}.build_requests SET decided_at = now() - interval '3601 seconds' "
                             'WHERE id = %s', (late['id'],))
        served.start()
        done = self.wait_for(late['id'])
        self.assertEqual(done['state'], 'expired')
        self.assertIn('ask for the build again', done['problem'])
        self.assertIsNone(done['recovery']['run'])
        self.assertIn('worker', done['recovery']['message'])
        self.assertEqual(self.runs(), [])

    def test_cancelling_in_each_state(self):
        served = self.service(start=False)
        waiting = self.call(served, 'request_build', SCORE, actor=AGENT)
        queued = self.call(served, 'request_build', SCORE)
        for asked in (waiting, queued):
            cancelled = self.call(served, 'cancel_build', {'request': asked['id']}, actor=AGENT)
            detail = self.shown(asked['id'])
            self.assertIsNone(detail['recovery']['run'])
            self.assertIn('cancelled', detail['recovery']['message'])
            self.assertEqual((cancelled['state'], cancelled['problem']), ('cancelled', 'Cancelled by An agent.'))
        self.assertEqual(self.refused(served, 'cancel_build', {'request': waiting['id']}).code, 'not-cancellable')

        self.hold_numbers()
        running = self.call(served, 'request_build', SCORE)
        served.start()
        self.wait_until(lambda: (self.hold / 'started').exists())
        self.assertEqual(self.shown(running['id'])['state'], 'running')
        asked = self.call(served, 'cancel_build', {'request': running['id']}, actor=AGENT)
        self.assertEqual((asked['state'], asked['cancel_requested']), ('running', True))
        done = self.wait_for(running['id'])
        self.assertEqual(done['state'], 'cancelled', done['problem'])
        self.assertEqual([(run['reference'], run['state']) for run in done['runs']], [('datasets/numbers', 'cancelled')])
        self.assertEqual(done['recovery']['run'], done['runs'][0]['id'])
        self.assertIn('stopped', done['recovery']['message'])
        self.assertEqual(launcher.strays(done['runs'][0]['id']), [])
        self.assertEqual(self.refused(served, 'cancel_build', {'request': running['id']}).code, 'not-cancellable')
        rows = [(row['operation'], row['outcome']) for row in self.activity()]
        self.assertEqual(rows[:2], [('cancel_build', 'not-cancellable'), ('cancel_build', 'done')])

    def test_worker_pid_reuse_fails_the_request_without_retrying(self):
        served = self.service(start=False)
        asked = self.call(served, 'request_build', SCORE)
        with self.opened() as project:
            build_requests.take(project)
            self.assertEqual(build_requests.reap_orphans(project), [])
            with builds_base.reused_pid():
                self.assertEqual(build_requests.reap_orphans(project), [asked['id']])
            self.assertIsNone(build_requests.take(project))
        self.assertEqual(self.shown(asked['id'])['state'], 'failed')

    def test_a_running_request_whose_process_is_gone_fails(self):
        served = self.service(start=False)
        asked = self.call(served, 'request_build', SCORE)
        other = self.call(served, 'request_build', {'targets': ['recipes/fit-b']}, actor=AGENT)
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()
        with self.opened() as project:
            for request_id, pid, boot in ((asked['id'], gone.pid, builds.boot_id()),
                                          (other['id'], os.getpid(), 'another-boot')):
                project._execute("UPDATE {schema}.build_requests SET state = 'running', started_at = now(), "
                                 'owner_pid = %s, owner_boot = %s WHERE id = %s', (pid, boot, request_id))
        served.start()
        for request_id in (asked['id'], other['id']):
            done = self.wait_for(request_id, ('failed',))
            self.assertEqual(done['problem'], build_requests.ORPHAN_PROBLEM)
        self.assertEqual(self.runs(), [])

    def test_a_second_service_on_the_project_runs_nothing(self):
        first = self.service()
        second = self.service()
        self.assertEqual((first.call('summary', {}, OWNER)['worker'], second.call('summary', {}, OWNER)['worker']),
                         ('running', 'elsewhere'))
        first.close()
        self.assertEqual(first.call('summary', {}, OWNER)['worker'], 'stopped')

        # Another process holds the lock: a started service runs nothing until it is let go.
        path = os.path.join(local.home(self.project_id), service_module.WORKER_LOCK)
        self.wait_until(lambda: second.call('summary', {}, OWNER)['worker'] == 'running')  # it took it over
        second.close()
        descriptor = os.open(path, os.O_RDWR)
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        try:
            third = self.service()
            self.assertEqual(third.call('summary', {}, OWNER)['worker'], 'elsewhere')
            asked = self.call(third, 'request_build', SCORE)
            time.sleep(0.6)
            self.assertEqual(self.shown(asked['id'])['state'], 'queued')
            self.assertEqual(self.runs(), [])
        finally:
            os.close(descriptor)
        self.assertEqual(self.wait_for(asked['id'])['state'], 'succeeded')

    def test_close_stops_a_running_request_in_time(self):
        self.hold_numbers()
        served = self.service()
        asked = self.call(served, 'request_build', SCORE)
        self.wait_until(lambda: (self.hold / 'started').exists())
        run_id = self.runs()[0]['id']
        self.assertTrue(launcher.strays(run_id))
        started = time.monotonic()
        served.close()
        self.assertLess(time.monotonic() - started, service_module.CLOSE_SECONDS)
        self.assertEqual(served.call('summary', {}, OWNER)['worker'], 'stopped')
        self.assertEqual(launcher.strays(run_id), [])
        done = self.shown(asked['id'])
        self.assertEqual((done['state'], done['cancel_requested']), ('cancelled', True))
        self.assertEqual([run['state'] for run in done['runs']], ['cancelled'])
        served.close()  # twice is fine

    def test_an_exception_in_the_worker_fails_the_request_and_the_worker_goes_on(self):
        served = self.service(start=False)
        broken = self.call(served, 'request_build', {'targets': ['datasets/numbers']})
        later = self.call(served, 'request_build', {'targets': ['recipes/fit-b']})
        calls = []
        real = builds.execute

        def execute(*arguments, **options):
            calls.append(arguments)
            if len(calls) == 1:
                raise RuntimeError('a fault')
            return real(*arguments, **options)

        with mock.patch.object(builds, 'execute', execute), self.assertLogs(service_module.__name__, 'ERROR'):
            served.start()
            failed = self.wait_for(broken['id'])
            done = self.wait_for(later['id'])
        self.assertEqual((failed['state'], failed['problem']), ('failed', 'RuntimeError: a fault'))
        self.assertEqual(done['state'], 'succeeded', done['problem'])


class Expect(RequestCase):
    """builds.execute's expect and stop."""

    def approved(self, *targets):
        with self.opened() as project:
            made = builds_base.plan.build_plan(project, list(targets))
            return made, build_requests.covers(project, made, list(targets), every=False, scratch=False)

    def test_a_definition_changed_after_approval_stops_the_build_before_its_step(self):
        for where in ('database', 'disk'):
            with self.subTest(where):
                with self.opened() as project:
                    project._execute('UPDATE {schema}.products SET current = false')
                made, covers = self.approved('recipes/fit-a')
                original = (self.folder / 'recipes' / 'fit-a.json').read_text(encoding='utf-8')
                changed = original.replace('Fit a, from a settings file', f'Fit a, changed in the {where}')

                def on_event(kind, item):
                    if kind == 'end' and item['reference'] == 'datasets/numbers':
                        if where == 'database':
                            with self.opened() as project:
                                project.set_definition('recipes/fit-a', changed)
                        else:
                            (self.folder / 'recipes' / 'fit-a.json').write_text(changed, encoding='utf-8')

                before = len(self.runs('recipes/fit-a'))
                with self.assertRaises(ProjectError) as raised:
                    builds.execute(self.folder, made, confirm=lambda _plan: True, expect=covers, on_event=on_event)
                self.assertEqual((raised.exception.code, raised.exception.references), ('stale', ['recipes/fit-a']))
                self.assertEqual(self.runs('datasets/numbers')[0]['state'], 'succeeded')  # finished steps stay
                self.assertEqual(len(self.runs('recipes/fit-a')), before)                 # never started
                with self.opened() as project:  # put it back for the next round
                    if where == 'database':
                        project.set_definition('recipes/fit-a', original)
                        project.save()
                (self.folder / 'recipes' / 'fit-a.json').write_text(original, encoding='utf-8')

    def test_another_commit_is_refused_before_anything_runs(self):
        made, covers = self.approved('datasets/numbers')
        self.write_code('make_data.py', (self.code / 'make_data.py').read_text() + '# later\n')
        self.commit('Later.')
        asked = []
        with self.assertRaises(ProjectError) as raised:
            builds.execute(self.folder, made, confirm=lambda given: asked.append(given) or True, expect=covers)
        self.assertEqual(raised.exception.code, 'stale')
        self.assertEqual((asked, self.runs()), ([], []))

    def test_unchanged_runs_and_stop_ends_the_build(self):
        made, covers = self.approved('benchmarks/score')
        calls = []

        def stop():
            calls.append(len(calls))
            return len(calls) > 2

        done = builds.execute(self.folder, made, confirm=lambda _plan: True, expect=covers, stop=stop)
        self.assertFalse(done['ok'])
        self.assertEqual(self.ran(done), [('datasets/numbers', '', 'succeeded'), ('recipes/fit-a', '', 'succeeded')])
        done = builds.execute(self.folder, self.plan('benchmarks/score'), confirm=lambda _plan: True,
                              expect=self.approved('benchmarks/score')[1])
        self.assertTrue(done['ok'])
        self.assertEqual(len(done['steps']), 2)  # the two subjects

    def test_estimates_are_given_in_utc(self):
        self.build('datasets/numbers')
        builds.estimate(self.folder, ['recipes/fit-a'])
        with self.opened() as project:
            project._connection.execute("SET TIME ZONE 'Asia/Manila'")
            project._execute("UPDATE {schema}.estimates SET measured_at = '2026-11-12 08:00:00+08'")
            found = builds.stored_estimates(project)
        self.assertEqual(found['recipes/fit-a']['measured_at'], '2026-11-12T00:00:00+00:00')


class Commands(RequestCase):
    """requests, approve and decline on the command line."""

    def run_cli(self, *arguments, stdin=''):
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, '-m', 'tuldok_project', *map(str, arguments)], cwd=REPOSITORY,
                              env=environment, input=stdin, capture_output=True, text=True, timeout=120)

    def test_failed_command_points_to_the_same_run_after_a_successful_input(self):
        self.edit('recipes/fit-a', lambda doc: doc['run'].setdefault('env', {}).update(BUILDABLE_FAIL='train'))
        service = self.service()
        request = self.call(service, 'request_build', SCORE)['id']
        detail = self.call(service, 'wait_build', {'request': request, 'seconds': 30}, AGENT)
        self.assertEqual(detail['state'], 'failed', detail)
        built, failed = detail['runs']
        self.assertEqual((built['state'], failed['state']), ('succeeded', 'failed'))
        self.assertEqual(detail['recovery']['run'], failed['id'])
        self.assertIn(failed['reference'], detail['recovery']['message'])
        answer = self.run_cli('request', self.folder, request)
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertIn(detail['recovery']['message'], answer.stdout)
        self.assertIn(failed['id'], answer.stdout)
        self.assertEqual(self.call(service, 'build_request', {'request': request}, AGENT)['runs'], detail['runs'])

    def test_cli_and_python_collect_the_same_decline(self):
        from tuldok_project import v1
        service = self.service(start=False)
        request = self.call(service, 'request_build', SCORE, AGENT)['id']
        self.call(service, 'decline_build', {'request': request, 'reason': 'Review data.'})
        with v1.Project(self.folder) as client:
            expected = client.wait(request)
        result = self.run_cli('request', self.folder, request, '--wait', '5', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(expected['recovery'])
        self.assertEqual(json.loads(result.stdout), expected)
        immediate = self.run_cli('request', self.folder, request)
        self.assertIn('declined', immediate.stdout)
        self.assertIn('Review data.', immediate.stdout)

    def test_blocked_step_refuses_direct_and_requested_work(self):
        target = 'steps/gpu-one'
        self.edit(target, lambda document: document.update(
            earlier_work={'rebuild': 'needs-work', 'reason': 'Restore the original settings.'}))
        served = self.service(start=False)
        failure = self.refused(served, 'request_build', {'targets': [target]}, actor=AGENT)
        self.assertEqual(failure.code, 'blocked')
        self.assertEqual(failure.references, [target])
        result = self.run_cli('build', self.folder, target, '--yes')
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(failure), result.stderr)
        self.assertEqual(self.call(served, 'build_requests', {})['requests'], [])
        self.assertEqual(self.runs(), [])

    def experiment_request(self, *, link=False):
        name = 'exp_validation'
        root = self.code / name
        root.mkdir()
        if link:
            (root / 'model.py').symlink_to('../score.py')
        else:
            (root / 'model.py').write_text('raise AssertionError("never launch")\n')
        (root / 'README.md').write_text('x' * 65537 if link else 'Prior question <img src=x>')
        path = self.folder / 'benchmarks' / (name + '.json')
        definition = json.loads((path.parent / 'score.json').read_text())
        definition['run']['command'][1:2] = ['-m', name + '.model']
        definition['run']['sources'] = [name + '/model.py']
        path.write_text(json.dumps(definition))
        self.commit('Propose a new validation experiment.')
        served = self.service(start=False)
        request = self.call(served, 'request_build', dict(targets=['benchmarks/' + name]), AGENT)
        return served, dict(request=request['id'], preview=True, include_experiment=True), root

    def test_committed_experiment_is_owner_only_and_part_of_the_same_preview(self):
        from tuldok_project import v1
        served, query, root = self.experiment_request()
        (root / 'model.py').write_text('local edit')
        with mock.patch.object(build_requests, 'covers', wraps=build_requests.covers) as read:
            self.assertEqual(self.refused(served, 'build_request', query, AGENT).code, 'forbidden')
            self.assertEqual(self.refused(served, 'build_request', dict(query, preview=False)).code, 'invalid')
            self.assertEqual(read.call_count, 0)
            shown = self.call(served, 'build_request', query)
            read.assert_called_once()
        pack = shown['experiment']
        self.assertEqual(pack['commit'], shown['covers']['commit'])
        self.assertEqual(pack['target'], 'benchmarks/exp_validation')
        self.assertEqual(pack['files']['model']['text'], 'raise AssertionError("never launch")\n')
        self.assertEqual(pack['files']['note']['text'], 'Prior question <img src=x>')
        self.assertEqual(pack['files']['model']['path'], 'code/exp_validation/model.py')
        self.assertEqual(json.loads(pack['files']['definition']['text'])['run']['command'],
                         shown['preview']['steps'][-1]['command'])
        self.assertNotIn('experiment', self.call(served, 'build_request', dict(query, include_experiment=False)))
        self.assertEqual(v1.review_request(self.folder, query['request'])['experiment'], pack)
        cli = self.run_cli('request', self.folder, query['request'], '--experiment', '--json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout)['experiment'], pack)
        self.commit('Change the implementation.')
        stale = self.call(served, 'build_request', query)
        self.assertIsNone(stale['preview'])
        self.assertNotIn('experiment', stale)
        self.assertFalse(self.runs())

    def test_review_never_follows_an_entry_link_or_a_modified_definition(self):
        served, query, root = self.experiment_request(link=True)
        pack = self.call(served, 'build_request', query)['experiment']
        for role in ('model', 'note'):
            self.assertIn('problem', pack['files'][role])
            self.assertNotIn('text', pack['files'][role])
        self.edit(pack['target'], lambda doc: doc.update(title='Uncommitted'))
        request = self.call(served, 'request_build', dict(targets=[pack['target']]), AGENT)
        shown = self.call(served, 'build_request', dict(query, request=request['id']))
        self.assertIn('problem', shown['experiment'])
        self.assertNotIn('files', shown['experiment'])
        self.assertEqual(shown['state'], 'awaiting-approval')

    def test_targets_only_refuses_extra_jobs_and_allows_frozen_reuse(self):
        from tuldok_project import v1
        path = self.temporary / 'frozen.json'
        target = 'benchmarks/score'
        served = self.service(start=False)
        with v1.Project(self.folder, request=True) as client:
            plain = client.plan(target)
            dependencies = [s['reference'] for s in plain['steps']
                            if s['action'] == 'build' and s['reference'] != target]
            self.assertIn('recipes/fit-a', dependencies)
            with self.assertRaises(v1.Error) as failure:
                client.plan(target, targets_only=True)
            self.assertEqual(failure.exception.references, dependencies)
            self.assertEqual(failure.exception.code, 'blocked')
            for operation in ('plan', 'request_build'):
                refused = self.refused(served, operation, dict(SCORE, targets_only=True), AGENT)
                self.assertEqual(str(refused), str(failure.exception))
                for selection in (dict(every=True), dict(eligible=True)):
                    args = dict(targets=[], targets_only=True, **selection)
                    self.assertEqual(self.refused(served, operation, args, AGENT).code, 'invalid')
            with self.assertRaises(v1.Error):
                client.submit(plain, key='4' * 32, targets_only=True)
            for command, options in [('plan', ['--save-review', path]), ('build', ['--yes'])]:
                result = self.run_cli(command, self.folder, target, '--targets-only', *options)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(str(failure.exception), result.stderr)
            self.assertFalse(path.exists())
            self.assertFalse(client.call('build_requests')['requests'])
            self.assertFalse(self.runs())
            self.assertTrue(self.build(*dependencies)['ok'])
            before = self.runs()
            guarded = client.plan(target, targets_only=True)
            self.assertEqual(guarded['counts']['build'], 1)
            result = self.run_cli('plan', self.folder, target, '--targets-only', '--save-review', path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(path.read_text())['review'], guarded['review'])
            pending = client.submit(guarded, key='4' * 32, targets_only=True)
            self.assertEqual(pending['state'], 'awaiting-approval')
            self.assertEqual([r['reference'] for r in pending['covers']['steps']], [target])
            self.assertTrue(set(dependencies).issubset(pending['covers']['products']))
            self.edit('recipes/fit-a', lambda doc: doc['run'].update(resources={'disk_gb': 0.25}))
            self.assertEqual(self.refused(served, 'approve_build', dict(request=pending['id'])).code, 'stale')
            self.assertEqual(before, self.runs())

    def test_build_review_transfers_selection_without_approval(self):
        import shlex

        path = self.temporary / 'build choice.json'
        target = 'steps/gpu-one'
        preview = self.run_cli('plan', self.folder, target, '--save-review', path)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(preview.stdout.count('--yes'), 1)
        command = shlex.split(preview.stdout.splitlines()[-1])
        self.assertEqual(command, ['tu', 'build', str(self.folder), '--review', str(path)])
        original = path.read_bytes()
        saved = json.loads(original)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(saved, dict(format='tuldok_build_review_v1', project=self.project_id, targets=[target],
                                     every=False, recover=False, review=saved['review']))
        collision = self.run_cli('plan', self.folder, 'steps/gpu-two', '--save-review', path)
        self.assertNotEqual(collision.returncode, 0)
        self.assertEqual(path.read_bytes(), original)
        closed = self.run_cli(*command[1:])
        self.assertEqual(closed.returncode, 1, closed.stderr)
        self.assertIn('Standard input ended before confirmation', closed.stderr)
        declined = self.run_cli(*command[1:], stdin='n\n')
        self.assertEqual(declined.returncode, 1, declined.stderr)
        self.assertFalse(self.runs())
        done = self.run_cli(*command[1:], '--env', 'BUILDABLE_HOLD_SECONDS=0', '--yes')
        self.assertEqual(done.returncode, 0, done.stderr)
        stale = self.run_cli(*command[1:], '--yes')
        self.assertIn('changed after planning', stale.stderr)
        reuse = self.temporary / 'reuse.json'
        current = self.run_cli('plan', self.folder, target, '--save-review', reuse)
        self.assertEqual(current.returncode, 0)
        self.assertNotIn('--yes', current.stdout)
        self.assertIn('Nothing was run', self.run_cli('build', self.folder, '--review', reuse).stdout)
        self.assertEqual([row['reference'] for row in self.runs()], [target])

    def test_local_and_served_reviews_reject_commit_drift(self):
        target = 'steps/gpu-one'
        path = self.temporary / 'review.json'
        preview = self.run_cli('plan', self.folder, target, '--save-review', path, '--json')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        reviewed = json.loads(preview.stdout)
        from tuldok_project import v1
        with v1.Project(self.folder) as client:
            self.assertEqual(client.plan(target)['review'], reviewed['review'])
        self.write_code('other.py', '# changed\n')
        self.commit('Change revision')
        failure = self.refused(self.service(start=False), 'request_build',
                               dict(targets=[target], review=reviewed['review']), actor=AGENT)
        self.assertEqual(failure.code, 'stale')
        refused = self.run_cli('build', self.folder, '--review', path, '--yes')
        self.assertEqual(refused.returncode, 1)
        self.assertIn(str(failure), refused.stderr)
        self.assertFalse(self.runs())

    def test_build_review_rejects_mixed_or_invalid_choices(self):
        path = self.temporary / 'review.json'
        target = 'steps/gpu-one'
        preview = self.run_cli('plan', self.folder, target, '--save-review', path)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        saved = json.loads(path.read_text())
        for flag in [target, '--scratch', '--recover', '--eligible', '--all']:
            refused = self.run_cli('build', self.folder, flag, '--review', path, '--yes')
            self.assertIn('--review alone', refused.stderr)
        for change in [dict(project='a' * 32), dict(yes=True), dict(targets=[target, target]),
                       dict(targets=['steps/gpu-two']), dict(recover=True), dict(review='bad')]:
            path.write_text(json.dumps(dict(saved, **change)))
            refused = self.run_cli('build', self.folder, '--review', path, '--yes')
            self.assertNotEqual(refused.returncode, 0, change)
            self.assertNotIn('Traceback', refused.stderr)
        self.assertFalse(self.runs())

    def test_review_one_current_plan_for_all_and_eligible(self):
        from tuldok_project import plan

        for flag in ['--all', '--eligible']:
            path = self.temporary / (flag + '.json')
            preview = self.run_cli('plan', self.folder, flag, '--save-review', path, '--json')
            self.assertEqual(preview.returncode, 0, preview.stderr)
            saved = json.loads(path.read_text())
            self.assertEqual(saved['every'], flag == '--all')
            self.assertEqual(saved['targets'], json.loads(preview.stdout)['targets'])
            with self.opened() as project, mock.patch.object(plan, 'build_plan', wraps=plan.build_plan) as prepare, \
                    mock.patch.object(build_requests, '_head', wraps=build_requests._head) as head:
                made = plan.review(project, saved['targets'], every=saved['every'], expected=saved['review'])
                self.assertEqual(made['review'], saved['review'])
                self.assertEqual((prepare.call_count, head.call_count), (1, 1))
        self.edit('steps/gpu-one', lambda doc: doc['run'].setdefault('env', {}).update(TEST='changed'))
        refused = self.run_cli('build', self.folder, '--review', path, '--yes')
        self.assertIn('changed after planning', refused.stderr)
        self.assertFalse(self.runs())

    def test_recover_one_draft_through_cli_and_service(self):
        target = 'steps/gpu-one'
        self.assertTrue(self.build(target, 'steps/gpu-two', scratch=True,
                                   extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        originals = {r['id'] for r in self.runs()}
        served = self.service(start=False)
        request = dict(targets=[target], recover=True)
        normal = self.call(served, 'plan', {'targets': [target]})
        self.assertEqual(normal['counts']['build'], 0)
        self.assertIn('recover', ' '.join(normal['notes']))
        path = self.temporary / 'recover.json'
        cli = self.run_cli('plan', self.folder, target, '--recover', '--json', '--save-review', path)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        planned = json.loads(cli.stdout)
        service_plan = self.call(served, 'plan', request, actor=AGENT)
        for reviewed in (planned, service_plan):
            self.assertIn('worktree', ' '.join(reviewed['notes']))
            self.assertIn('free', reviewed['notes'][0])
            self.assertEqual(reviewed['counts']['build'], 1)
        # Capacity is live. The actual approval material must be identical.
        self.assertEqual({k: v for k, v in planned.items() if k != 'notes'},
                         {k: v for k, v in service_plan.items() if k != 'notes'})
        asked = self.call(served, 'request_build', dict(request, review=planned['review']), actor=AGENT)
        self.assertEqual(asked['state'], 'awaiting-approval')
        self.call(served, 'decline_build', dict(request=asked['id'], reason='preserve draft'))
        self.assertEqual({r['id'] for r in self.runs()}, originals)
        for args, options in ((dict(targets=[], every=True, recover=True), ['--all']),
                              (dict(request, scratch=True), [target, '--scratch'])):
            error = self.refused(served, 'request_build', args, actor=AGENT)
            self.assertEqual(error.code, 'invalid')
            refused = self.run_cli('build', self.folder, *options, '--recover', '--yes')
            self.assertEqual(refused.returncode, 1, refused.stderr)
            self.assertIn(str(error), refused.stderr)
        self.assertEqual({r['id'] for r in self.runs()}, originals)
        completed = self.run_cli('build', self.folder, '--review', path, '--yes')
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn('command ["python", "hold.py", "--out", "{output}"]', ' '.join(completed.stdout.split()))
        self.assertEqual(self.call(served, 'plan', request)['counts']['build'], 0)
        self.assertEqual({r['id'] for r in self.runs() if r['scratch']}, originals)
        self.assertEqual([r['reference'] for r in self.runs() if not r['scratch']], [target])

    def test_requests_approve_and_decline(self):
        empty = self.run_cli('requests', self.folder)
        self.assertEqual((empty.returncode, empty.stdout), (0, 'No build has been requested.\n'), empty.stderr)
        served = self.service(start=False)
        first = self.call(served, 'request_build', SCORE, actor=AGENT)
        second = self.call(served, 'request_build', {'targets': ['recipes/fit-b']}, actor=AGENT)

        listed = self.run_cli('requests', self.folder)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        table = listed.stdout.splitlines()
        self.assertEqual(table[0].split(), ['request', 'state', 'asked', 'by', 'targets'])
        self.assertEqual([line.split()[0] for line in table[1:]], [second['id'], first['id']])
        self.assertIn('awaiting-approval', table[1])
        rows = json.loads(self.run_cli('requests', self.folder, '--json').stdout)
        self.assertEqual([row['id'] for row in rows], [second['id'], first['id']])
        self.assertNotIn('covers', rows[0])

        from tuldok_project import v1
        with v1.Project(self.folder) as client:
            preview = client.status(first['id'], preview=True)['preview']
        read = self.run_cli('request', self.folder, first['id'], '--preview', '--json')
        self.assertEqual(read.returncode, 0, read.stderr)
        self.assertEqual(json.loads(read.stdout)['preview']['steps'], preview['steps'])
        refused = self.run_cli('approve', self.folder, first['id'][:8], stdin='n\n')
        self.assertIn('Launcher limits per run', refused.stdout)
        self.assertEqual(refused.returncode, 1, refused.stderr)
        self.assertIn('benchmarks/score  subjects fit-a, zero', refused.stdout)
        self.assertTrue(refused.stdout.endswith('Approve this? [y/N] \nNothing was approved.\n'), refused.stdout)
        self.assertEqual(self.shown(first['id'])['state'], 'awaiting-approval')

        approved = self.run_cli('approve', self.folder, first['id'][:8], stdin='y\n')
        self.assertEqual(approved.returncode, 0, approved.stderr)
        self.assertIn(f'Approved: request {first["id"]} is queued.', approved.stdout)
        shown = self.shown(first['id'])
        self.assertEqual((shown['state'], shown['decided_by']),
                         ('queued', {'actor_id': None, 'kind': 'owner', 'label': 'command line'}))

        again = self.run_cli('approve', self.folder, first['id'], '--yes')
        self.assertEqual(again.returncode, 1)
        self.assertIn('only a request awaiting approval', again.stderr)
        missing = self.run_cli('decline', self.folder, 'abcdef12')
        self.assertEqual(missing.returncode, 1)
        declined = self.run_cli('decline', self.folder, second['id'], '--reason', 'Fit b is not wanted.')
        self.assertEqual(declined.returncode, 0, declined.stderr)
        shown = self.shown(second['id'])
        self.assertEqual((shown['state'], shown['problem']), ('declined', 'Fit b is not wanted.'))
        usage = self.run_cli('decline', self.folder, second['id'], '--reason', 'x' * 401)
        self.assertEqual(usage.returncode, 2)

        rows = [(row['operation'], row['target'], row['outcome'], row['actor']['label']) for row in self.activity()]
        self.assertEqual(rows[:4], [('decline_build', second['id'], 'done', 'command line'),
                                    ('decline_build', 'abcdef12', 'not-found', 'command line'),
                                    ('approve_build', first['id'], 'not-awaiting', 'command line'),
                                    ('approve_build', first['id'][:8], 'done', 'command line')])
        self.assertEqual(len(rows), 6)  # and the two requests; the refused confirmation wrote nothing

        served.start()  # the app serving the folder runs what was approved on the command line
        self.assertEqual(self.wait_for(first['id'])['state'], 'succeeded')


class Reconnect(RequestCase):
    def test_targets_only_cannot_relabel_a_retry(self):
        from tuldok_project import v1
        with v1.Project(self.folder, request=True) as client:
            plan = client.plan('benchmarks/score')
            pending = client.submit(plan, key='6' * 32)
            with self.assertRaises(v1.Error) as failure:
                client.submit(plan, key='6' * 32, targets_only=True)
            self.assertIn(pending['id'], str(failure.exception))
            self.assertEqual(client.submit(plan, key='6' * 32)['id'], pending['id'])
            self.assertEqual(len(client.call('build_requests')['requests']), 1)

    def test_public_session_limits_and_reconnecting_cancel(self):
        from tuldok_project import v1
        catalog = v1.capabilities()
        self.assertIn('client_key', catalog['operations']['request_build']['arguments']['properties'])
        self.assertIn('cancelled', catalog['request_states'])
        with v1.Project(self.folder, edit=True) as reader:
            plan = reader.plan('benchmarks/score')
            for name, args in [('request_build', SCORE), ('save', {'publish_results': 'score'}),
                               ('approve_build', {'request': '123456'}), ('cancel_build', {'request': '123456'})]:
                with self.assertRaises(v1.Error) as refused:
                    reader.call(name, **args)
                self.assertEqual(refused.exception.code, 'forbidden')
        key = '9' * 32
        with v1.Project(self.folder, request=True) as writer:
            request = writer.submit(plan, key=key)
            self.assertEqual(request['state'], 'awaiting-approval')
        with v1.Project(self.folder, request=True, cancel=True) as resumed:
            self.assertEqual(resumed.submit(plan, key=key)['id'], request['id'])
            resumed.cancel(request['id'])
            status = resumed.status(request['id'])
            self.assertEqual((status['state'], status['runs']), ('cancelled', []))
            self.assertEqual(resumed.submit(plan, key=key)['state'], 'cancelled')
            self.assertEqual(len(resumed.call('build_requests')['requests']), 1)

    def test_key_reuses_the_original_request_after_lost_reply_and_completion(self):
        owner = self.service()
        review = self.call(owner, 'plan', SCORE)['review']
        args = dict(SCORE, review=review, client_key='a' * 32)
        asked = self.call(owner, 'request_build', args, actor=AGENT)
        self.assertEqual(asked['state'], 'awaiting-approval')
        fresh = self.service(start=False)
        self.assertEqual(self.call(fresh, 'request_build', args, actor=AGENT), asked)
        self.call(owner, 'approve_build', {'request': asked['id']})
        self.assertEqual(self.wait_for(asked['id'])['state'], 'succeeded')
        done = self.call(fresh, 'request_build', args, actor=AGENT)
        self.assertEqual((done['id'], done['state']), (asked['id'], 'succeeded'))
        for changed in (dict(args, targets=['datasets/numbers']), dict(args, recover=True),
                        dict(args, review='1' * 64)):
            error = self.refused(fresh, 'request_build', changed, actor=AGENT)
            self.assertEqual(error.code, 'conflict')
            self.assertEqual(error.references, [asked['id']])
        requests = self.call(owner, 'build_requests', {})['requests']
        self.assertEqual([item['id'] for item in requests], [asked['id']])

    def test_key_needs_an_agent_and_explicit_committed_review(self):
        served = self.service(start=False)
        args = dict(SCORE, review=self.call(served, 'plan', SCORE)['review'], client_key='b' * 32)
        for bad in (dict(args, scratch=True), dict(args, every=True), dict(args, eligible=True),
                    dict(SCORE, client_key=args['client_key']), dict(args, client_key='bad')):
            self.assertEqual(self.refused(served, 'request_build', bad, actor=AGENT).code, 'invalid')
        self.assertEqual(self.refused(served, 'request_build', args).code, 'invalid')
        self.assertEqual(self.call(served, 'build_requests', {})['requests'], [])
        first = self.call(served, 'request_build', args, actor=AGENT)
        second = self.call(served, 'request_build', args, actor=dict(AGENT, actor_id='other'))
        self.assertNotEqual(first['id'], second['id'])
        self.call(served, 'decline_build', {'request': first['id'], 'reason': 'too expensive'})
        replay = self.call(served, 'request_build', args, actor=AGENT)
        self.assertEqual((replay['state'], replay['problem']), ('declined', 'too expensive'))


if __name__ == '__main__':
    unittest.main()


class RequestOwnership(unittest.TestCase):
    def test_only_complete_records_a_request_finish(self):
        # Inventory literal SQL across the engine. The live tests cover the transitions themselves.
        writers = []
        update = re.compile(r'UPDATE\s+\S*build_requests\s+SET\s+.*?finished_at\s*=', re.I | re.S)
        for path in (REPOSITORY / 'tuldok_project').rglob('*.py'):
            source = path.read_text()
            if 'build_requests' not in source:
                continue
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.FunctionDef):
                    for item in ast.walk(node):
                        if isinstance(item, ast.Constant) and isinstance(item.value, str) and update.search(item.value):
                            writers.append((path.name, node.name))
        self.assertEqual(writers, [('build_requests.py', '_complete')])


class Waiting(RequestCase):
    def test_listener_does_not_block_decisions_and_returns_the_same_result(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        service = self.service(start=False)
        request = self.call(service, 'request_build', SCORE, AGENT)['id']
        args = {'request': request}
        listening = Event()
        receive = build_requests._receive

        def observed(*args):
            listening.set()
            return receive(*args)

        with ThreadPoolExecutor(1) as pool, mock.patch.object(build_requests, '_receive', observed):
            result = pool.submit(self.call, service, 'wait_build', dict(args, seconds=10), AGENT)
            self.assertTrue(listening.wait(4))
            self.call(service, 'decline_build', dict(args, reason='Change the control.'))
            answer = result.result(timeout=4)
        self.assertTrue(answer.pop('ended'))
        self.assertEqual(answer, self.call(service, 'build_request', args, AGENT))
        self.assertEqual(answer['problem'], 'Change the control.')

    def test_timeout_does_one_detail_read_and_never_queues_or_retries(self):
        service = self.service(start=False)
        request = self.call(service, 'request_build', SCORE, AGENT)['id']
        args = {'request': request, 'seconds': 1}
        with mock.patch.object(service, '_open', wraps=service._open) as opened:
            start = time.monotonic()
            answer = self.call(service, 'wait_build', args, AGENT)
            self.assertGreaterEqual(time.monotonic()-start, 0.9)
            self.assertEqual(opened.call_count, 1)
        self.assertEqual((answer['ended'], answer['state'], answer['runs']), (False, 'awaiting-approval', []))
        self.call(service, 'cancel_build', {'request': request}, AGENT)
        with mock.patch.object(build_requests, '_receive', side_effect=AssertionError):
            for _ in range(2):
                answer = self.call(service, 'wait_build', args, AGENT)
                self.assertEqual((answer['ended'], answer['state']), (True, 'cancelled'))
        self.assertEqual(len(self.call(service, 'build_requests', {})['requests']), 1)
        self.assertEqual(self.runs(), [])

    def test_only_inspectors_with_full_ids_and_bounded_waits_reach_the_listener(self):
        service = self.service(start=False)
        args = {'request': 'a' * 32, 'seconds': 5}
        with mock.patch.object(build_requests, '_connect', side_effect=AssertionError):
            denied = self.refused(service, 'wait_build', args, dict(AGENT, scopes=[]))
            self.assertEqual(denied.code, 'forbidden')
            for extra in [{'seconds': 0}, {'seconds': 121}, {'request': 'aaaaaa'}]:
                self.assertEqual(self.refused(service, 'wait_build', {**args, **extra}, AGENT).code, 'invalid')
        with mock.patch.object(build_requests, '_receive', side_effect=AssertionError):
            self.assertEqual(self.refused(service, 'wait_build', args, AGENT).code, 'not-found')

    def test_wakeup_cannot_supply_an_outcome_or_cross_projects(self):
        service = self.service(start=False)
        request = self.call(service, 'request_build', SCORE, AGENT)['id']
        args = {'request': request, 'seconds': 10}
        with mock.patch.object(build_requests, '_receive', return_value=None):
            shown = self.call(service, 'wait_build', args, AGENT)
            self.assertEqual((shown['state'], shown['ended']), ('awaiting-approval', False))
            with mock.patch.object(service, 'project_id', 'f' * 32):
                self.assertEqual(self.refused(service, 'wait_build', args, AGENT).code, 'conflict')
