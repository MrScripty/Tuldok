"""A real training command, CLI requests and an independently checked stop."""
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from test_tuldok_project_build_requests import REPOSITORY, RequestCase
from tuldok_log import checkpoints
from tuldok_project import builds, check, launcher, v1
from tuldok_project.errors import ProjectError

FIT = 'recipes/fit-a'
TRAINER = f"""
from pathlib import Path
import sys
import time
sys.path.insert(0, {str(REPOSITORY)!r})
from tuldok_log import checkpoints, checkpoint_stop

out = Path(sys.argv[sys.argv.index('--out') + 1])
with checkpoint_stop.CheckpointStop() as stop:
    deadline = time.monotonic() + 15
    while not (out / 'release').exists():
        if time.monotonic() > deadline:
            raise TimeoutError
        time.sleep(.01)
    assert stop.requested()
    item = checkpoints.publish(out, 7, lambda stream: stream.write(b'weights'), compatibility='test')
"""


class Deadline(unittest.TestCase):
    def test_late_registration_still_gets_one_request_and_the_original_deadline(self):
        limits = dict(wall_seconds=4.25, disk_bytes=1000, checkpoint_before_timeout_seconds=2)
        clock = 0
        sweeper = mock.Mock(run_id='a' * 32)
        with tempfile.TemporaryDirectory() as path:
            ready = Path(path) / 'checkpoint-ready'
            request = Path(path) / 'checkpoint-request'
            requested = []

            def advance(seconds):
                nonlocal clock
                if clock < 2.75:
                    self.assertFalse(request.exists())
                if request.is_file():
                    requested.append(clock)
                    request.unlink()
                clock += seconds
                if clock >= 2.75:
                    ready.write_text(sweeper.run_id)

            with mock.patch.object(launcher, '_leader_exited', return_value=False), \
                    mock.patch.object(launcher.time, 'monotonic', side_effect=lambda: clock):
                reason = launcher._watch(None, sweeper, 0, path, limits, [], wake=advance)
            self.assertEqual(requested, [2.75])
            self.assertEqual((reason, clock), ('timed-out', 4.25))

    def interrupt(self, *, wall=25, second=None, registered=True, disk=1000):
        limits = dict(wall_seconds=wall, disk_bytes=disk, checkpoint_before_timeout_seconds=1)
        clock = 0
        requests = [signal.SIGINT]
        sweeper = mock.Mock(run_id='a' * 32)
        with tempfile.TemporaryDirectory() as path:
            if registered:
                (Path(path) / 'checkpoint-ready').write_text(sweeper.run_id)
            request = Path(path) / 'checkpoint-request'

            def advance(seconds):
                nonlocal clock
                self.assertTrue(request.exists())
                clock += seconds
                if second == 'file':
                    (Path(path) / launcher.CANCEL_FILE).touch()
                elif second:
                    requests.append(second)

            with mock.patch.object(launcher, '_leader_exited', return_value=False), \
                    mock.patch.object(launcher.time, 'monotonic', side_effect=lambda: clock):
                reason = launcher._watch(None, sweeper, 0, path, limits, requests, wake=advance,
                                         checkpoint_on_interrupt=True)
            return reason, clock, request.exists()

    def test_interrupt_wait_is_bounded_by_grace_and_existing_limits(self):
        self.assertEqual(self.interrupt(), ('cancelled', 10, True))
        self.assertEqual(self.interrupt(wall=3.25), ('timed-out', 3.25, True))
        self.assertEqual(self.interrupt(disk=1), ('over-disk', launcher.DISK_INTERVAL, True))

    def test_other_stops_preempt_the_checkpoint_wait(self):
        self.assertEqual(self.interrupt(registered=False), ('cancelled', 0, False))
        for second in [signal.SIGINT, signal.SIGTERM, 'file']:
            self.assertEqual(self.interrupt(second=second), ('cancelled', launcher.WATCH_INTERVAL, True))

    def test_only_recipes_support_checkpoint_stops(self):
        run = dict(resources=dict(wall_hours=1, checkpoint_before_timeout_seconds=30))
        for kind in ['dataset', 'step', 'benchmark']:
            add = mock.Mock()
            check.check_execution(dict(run=run), kind, 'test', add)
            self.assertTrue(any(c.args[2] == '/run/resources/checkpoint_before_timeout_seconds'
                                for c in add.call_args_list), kind)

    def test_margin_requires_the_private_run_directory(self):
        with tempfile.TemporaryDirectory() as path:
            for target in [None, '/somewhere/else']:
                env = {} if target is None else {'TULDOK_CHECKPOINT_STOP': target}
                limits = dict(wall_seconds=10, disk_bytes=1000, checkpoint_before_timeout_seconds=2)
                with self.assertRaisesRegex(ValueError, 'checkpoint stop directory'):
                    launcher._check_arguments(['python'], env, 'a' * 32, path, limits)


class CheckpointStop(RequestCase):
    def exercise(self, ending, expected):
        self.write_code('train.py', TRAINER + '    ' + ending.replace('\n', '\n    '))
        self.commit('Opt in at a safe boundary')
        launch = launcher.run
        requests = []

        def run(**kwargs):
            if kwargs['argv'] and any(s.endswith('train.py') for s in kwargs['argv']):
                directory = Path(kwargs['directory'])

                def tick(_elapsed):
                    if requests or not (directory / 'checkpoint-ready').exists():
                        return
                    try:
                        result = subprocess.run([sys.executable, '-m', 'tuldok_project', 'cancel', self.folder,
                                                 kwargs['run_id'], '--checkpoint', '--json'],
                                                capture_output=True, text=True, timeout=10)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        requests.append(json.loads(result.stdout))
                        requests.append(v1.request_checkpoint_stop(self.folder, kwargs['run_id']))
                    finally:
                        (directory / 'output' / 'release').touch()
                kwargs['on_tick'] = tick
            return launch(**kwargs)

        with mock.patch.object(launcher, 'run', run):
            done = self.build(FIT)
        self.assertEqual(self.ran(done)[-1], (FIT, '', expected), done)
        self.assertEqual([r['already_asked'] for r in requests], [False, True], done)
        row = self.runs(FIT)[0]
        self.assertEqual(requests[0]['id'], row['id'])
        self.assertFalse((Path(row['directory']) / launcher.CANCEL_FILE).exists())
        return row

    def foreground(self, ending, *, opt_in=True, interrupt_twice=False):
        trainer = TRAINER.replace("not (out / 'release').exists()", "not stop.requested()")
        self.write_code('train.py', trainer + '    ' + ending)
        self.commit('Register the foreground trainer')
        cmd = [sys.executable, '-m', 'tuldok_project', 'build', self.folder, FIT, '--yes', '--json']
        if opt_in:
            cmd.append('--checkpoint-on-interrupt')
        with subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as child:
            try:
                # Opening the project to poll runs can take the CLI's startup lock.
                # Only this trainer registers for checkpoint stops in the fresh project.
                runs = self.home / self.project_id / builds.RUNS
                deadline = time.monotonic() + 12
                while time.monotonic() < deadline:
                    if child.poll() is not None:
                        output, error = child.communicate(timeout=4)
                        self.fail(f'Build exited before registration ({child.returncode}). {error or output}')
                    ready = next(runs.glob('*/checkpoint-ready'), None)
                    if ready and ready.read_bytes() == ready.parent.name.encode('ascii'):
                        child.send_signal(signal.SIGINT)
                        break
                    time.sleep(.05)
                else:
                    self.fail('Timed out waiting for foreground trainer registration.')
                if interrupt_twice:
                    pending = ready.parent / 'checkpoint-request'
                    deadline = time.monotonic() + 5
                    while not pending.exists() and time.monotonic() < deadline:
                        time.sleep(.02)
                    self.assertTrue(pending.exists())
                    child.send_signal(signal.SIGINT)
                output, error = child.communicate(timeout=4 if interrupt_twice else 15)
            finally:
                if child.poll() is None:
                    child.kill()
        self.assertEqual(child.returncode, 1, error)
        self.assertEqual(json.loads(output)['steps'][-1]['state'], 'cancelled')
        self.assertFalse(self.products(FIT))
        row = self.runs(FIT)[0]
        self.assertEqual(row['id'], ready.parent.name)
        return row

    def test_foreground_interrupt_confirms_a_safe_save(self):
        row = self.foreground('stop.finish(item)')
        self.assertIn('Verified the requested checkpoint at step 7', row['problem'])

    def test_foreground_interrupt_cannot_publish_unconfirmed_success(self):
        row = self.foreground('pass')
        self.assertIn('without confirming', row['problem'])

    def test_second_interrupt_ends_a_live_checkpoint_wait(self):
        row = self.foreground('time.sleep(30)', interrupt_twice=True)
        self.assertNotIn('Verified', row['problem'])

    def test_default_interrupt_is_immediate_even_when_registered(self):
        row = self.foreground('stop.finish(item)', opt_in=False)
        self.assertFalse((Path(row['directory']) / 'checkpoint-request').exists())

    def test_interrupt_option_requires_one_committed_recipe_at_a_time(self):
        for kwargs in [dict(recipe_jobs=2), dict(scratch=True)]:
            with self.assertRaisesRegex(ProjectError, 'checkpoint on interrupt'):
                builds.execute(self.folder, self.plan(FIT), confirm=self.fail, checkpoint_on_interrupt=True, **kwargs)

    def scheduled(self, ending, *, hours=0.002, seconds=5):
        trainer = TRAINER.replace("not (out / 'release').exists()", "not stop.requested()")
        self.write_code('train.py', trainer + '    ' + ending)
        resources = dict(wall_hours=hours, checkpoint_before_timeout_seconds=seconds)
        self.edit(FIT, lambda d: d['run'].update(resources=resources))
        self.commit('Budget time for a checkpoint')

    def test_scheduled_checkpoint_needs_no_interactive_request(self):
        self.scheduled('stop.finish(item)')
        step = next(s for s in self.plan(FIT)['steps'] if s['reference'] == FIT)
        self.assertEqual(step['limits']['checkpoint_before_timeout_seconds'], 5)
        done = self.build(FIT)
        self.assertEqual(self.ran(done)[-1], (FIT, '', 'cancelled'), done)
        row = self.runs(FIT)[0]
        self.assertIn('step 7', row['problem'])
        self.assertFalse(self.products(FIT))
        self.assertEqual(checkpoints.inspect_checkpoint(Path(row['directory']) / 'output', 7).run_id, row['id'])

    def test_scheduled_checkpoint_never_extends_the_deadline(self):
        self.scheduled('time.sleep(30)', hours=.001, seconds=2)
        done = self.build(FIT)
        self.assertEqual(self.ran(done)[-1], (FIT, '', 'timed-out'), done)
        row = self.runs(FIT)[0]
        self.assertTrue((Path(row['directory']) / 'checkpoint-request').is_file())
        self.assertIn('scheduled checkpoint stop did not finish', row['problem'])
        self.assertFalse(self.products(FIT))

    def test_scheduled_stop_requires_a_committed_recipe(self):
        self.scheduled('stop.finish(item)')
        with self.assertRaisesRegex(ProjectError, 'committed recipe'):
            self.build(FIT, scratch=True)

    def test_invalid_margins_are_rejected_before_launch(self):
        for hours, seconds in [(None, 10), (1, 0), (1, True), (1, 3600), (1, 3601), (.001, .5)]:
            resources = dict(checkpoint_before_timeout_seconds=seconds)
            if hours is not None:
                resources['wall_hours'] = hours
            with self.subTest(hours=hours, seconds=seconds), self.assertRaises(ProjectError) as raised:
                self.edit(FIT, lambda d: d['run'].update(resources=resources))
            self.assertTrue(any('checkpoint_before_timeout_seconds' in p.pointer for p in raised.exception.problems))

    def test_last_save_cannot_exceed_the_disk_budget(self):
        self.scheduled("stop.finish(item)", hours=.001, seconds=2)
        self.edit(FIT, lambda d: d['run']['resources'].update(disk_gb=.0000001))
        self.commit('Exercise the disk limit on exit')
        done = self.build(FIT)
        self.assertEqual(self.ran(done)[-1], (FIT, '', 'over-disk'), done)
        self.assertFalse(self.products(FIT))

    def test_stop_requires_verified_publication(self):
        row = self.exercise('stop.finish(item)', 'cancelled')
        self.assertIn('step 7', row['problem'])
        self.assertFalse(self.products(FIT))
        output = Path(row['directory']) / 'output'
        self.assertEqual(checkpoints.inspect_checkpoint(output, 7).run_id, row['id'])

    def test_damaged_payload_retains_failure(self):
        row = self.exercise("(out / item.path).write_bytes(b'corrupt')\nstop.finish(item)", 'failed')
        self.assertIn('verify', row['problem'])

    def test_an_error_exit_alone_is_never_a_save(self):
        self.exercise('sys.exit(checkpoint_stop.EXIT_STATUS)', 'failed')

    def test_completion_can_win_the_race(self):
        self.exercise("(out / 'weights.json').write_text('1')", 'succeeded')

    def test_override_never_reaches_a_trainer(self):
        key = 'TULDOK_CHECKPOINT_STOP'
        with mock.patch.object(launcher, 'run', wraps=launcher.run) as run:
            result = self.build(FIT, extra_env={key: str(self.temporary)})
            self.assertIn(key, result['steps'][0]['problem'])
            run.assert_not_called()

    def test_registration_and_request_are_private_to_this_attempt(self):
        row = dict(id='a' * 32, state='running', subject='', reference=FIT, commit='c' * 40,
                   directory=str(self.temporary), scratch=False)
        ready = self.temporary / 'checkpoint-ready'
        requested = self.temporary / 'checkpoint-request'
        with mock.patch.object(builds, 'run_details', return_value=row):
            ready.write_text('b' * 32)
            with self.assertRaises(ProjectError):
                builds.cancel(None, row['id'], checkpoint=True)
            ready.write_text(row['id'])
            for key, value in [('state', 'queued'), ('scratch', True), ('reference', 'datasets/numbers')]:
                with mock.patch.dict(row, {key: value}), self.assertRaises(ProjectError):
                    builds.cancel(None, row['id'], checkpoint=True)
            self.assertFalse(requested.exists())
            requested.symlink_to(ready)
            with self.assertRaises(ProjectError):
                builds.cancel(None, row['id'], checkpoint=True)
            self.assertEqual(ready.read_text(), row['id'])

    def test_no_fallback_to_immediate_cancel(self):
        row = dict(id='a' * 32, state='running', subject='', reference=FIT, commit='c' * 40,
                   directory=str(self.temporary), scratch=False)
        with mock.patch.object(builds, 'run_details', return_value=row):
            with self.assertRaises(ProjectError):
                builds.cancel(None, row['id'], checkpoint=True)
            self.assertFalse((self.temporary / launcher.CANCEL_FILE).exists())
            builds.cancel(None, row['id'])
            self.assertTrue((self.temporary / launcher.CANCEL_FILE).exists())


if __name__ == '__main__':
    unittest.main()
