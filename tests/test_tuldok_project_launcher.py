"""The launcher (spec-m6.md section 3): run, strays, stop_strays and progress.

Stand-in commands are small Python scripts run by the test interpreter under
the real custodian process. The module's intervals are shortened (run() hands
them to the custodian) so the file runs in seconds. Every test
kills whatever carries its run id when it ends, pass or fail, using its own
/proc scan rather than the code under test, and the run tests check that the
test process is left with no zombie child.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from unittest import mock
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tuldok_project import launcher  # noqa: E402

FAST = {'WATCH_INTERVAL': 0.02, 'DISK_INTERVAL': 0.1, 'STOP_GRACE': 0.6,
        'SWEEP_LIMIT': 3.0, 'SWEEP_PAUSE': 0.02}
GENEROUS = {'wall_seconds': 30, 'disk_bytes': 10 ** 9}


def _carriers(run_id):
    """Pids of live processes with exactly TULDOK_RUN_ID=<run_id>, found independently of launcher."""
    needle = f'TULDOK_RUN_ID={run_id}'.encode()
    found = []
    for name in os.listdir('/proc'):
        if not name.isdigit() or int(name) == os.getpid():
            continue
        try:
            with open(f'/proc/{name}/stat', 'rb') as file:
                state = file.read().rsplit(b')', 1)[1].split()[0]
            with open(f'/proc/{name}/environ', 'rb') as file:
                environ = file.read().split(b'\0')
        except OSError:
            continue
        if state != b'Z' and needle in environ:
            found.append(int(name))
    return found


def _kill_run(run_id):
    for _ in range(100):
        pids = _carriers(run_id)
        if not pids:
            return
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.02)


def _children(*, zombies=False):
    found = []
    for name in os.listdir('/proc'):
        if not name.isdigit():
            continue
        try:
            with open(f'/proc/{name}/stat', 'rb') as file:
                fields = file.read().rsplit(b')', 1)[1].split()
        except OSError:
            continue
        if int(fields[1]) == os.getpid() and (fields[0] == b'Z') == zombies:
            found.append(int(name))
    return found


def _zombie_children():
    return _children(zombies=True)


def _alive(pid):
    try:
        with open(f'/proc/{pid}/stat', 'rb') as file:
            return file.read().rsplit(b')', 1)[1].split()[0] not in (b'Z', b'X')
    except OSError:
        return False


class OwnerStatus(unittest.TestCase):
    def test_thread_group_leader_exit_does_not_discard_live_workers(self):
        # The process name can include spaces, closing parentheses and non-UTF8 bytes.
        for threads, exited in [(1, True), (2, False)]:
            record = b'42 (fit) \xff) Z ' + b'0 ' * 16 + str(threads).encode() + b' 0 9876543210 0'
            with mock.patch.object(launcher, '_proc_file', return_value=record):
                self.assertEqual(launcher.process_status(42), (9876543210, exited))

    def test_incomplete_process_record_cannot_prove_exit(self):
        with mock.patch.object(launcher, '_proc_file', return_value=b'42 (fit) Z 0 0'):
            self.assertIsNone(launcher.process_status(42))


class CancellationCadence(unittest.TestCase):
    def test_file_notices_are_hints_and_never_replace_exit_or_cancel_checks(self):
        from tuldok_project import _file_events
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with _file_events.listen(root) as wait:
                self.assertIsNotNone(wait)
                (root / 'unrelated').touch()
                self.assertTrue(wait(0.5))
                self.assertFalse(wait(0))
                self.assertFalse((root / 'cancel').exists())
            with _file_events.listen(root / 'missing') as wait:
                self.assertIsNone(wait)
            link = root / 'link'
            link.symlink_to(root)
            with _file_events.listen(link) as wait:
                self.assertIsNone(wait)

    def test_unavailable_notices_fall_back_and_close_the_private_descriptor(self):
        from tuldok_project import _file_events
        with mock.patch.object(_file_events, '_open', side_effect=OSError('limit')):
            with _file_events.listen('.') as wait:
                self.assertIsNone(wait)
        with mock.patch.object(_file_events, '_open', wraps=_file_events._open) as opened:
            with _file_events.listen('.') as wait:
                self.assertIsNotNone(wait)
                opened.assert_called_once()
        with self.assertRaises(OSError):
            os.fstat(wait.fd)

    def test_wait_notices_child_exit_without_closing_the_borrowed_pidfd(self):
        from tuldok_project import _file_events
        with tempfile.TemporaryDirectory() as directory, subprocess.Popen([sys.executable, '-c', 'pass']) as child:
            pidfd = os.pidfd_open(child.pid)
            try:
                with _file_events.listen(directory, pidfd=pidfd) as wait:
                    self.assertTrue(wait(3))
                self.assertTrue(os.fstat(pidfd))
            finally:
                os.close(pidfd)

    def test_wait_cannot_spend_a_full_interval_after_a_slow_disk_check(self):
        for use_events in (False, True):
            with self.subTest(events=use_events):
                now, waits = 0, []

                def measure(_directory):
                    nonlocal now
                    now += 0.375
                    return 0

                def wait(seconds):
                    nonlocal now
                    waits.append(seconds)
                    now += seconds

                def poll(_descriptor, timeout=0):
                    if timeout:
                        wait(timeout)
                    return False

                limits = dict(wall_seconds=1, disk_bytes=1024)
                with mock.patch.object(launcher, '_leader_exited', side_effect=poll), \
                        mock.patch.object(launcher.time, 'monotonic', side_effect=lambda: now), \
                        mock.patch.object(launcher, '_directory_size', side_effect=measure), \
                        mock.patch.object(launcher, 'DISK_INTERVAL', 0.5), \
                        mock.patch.object(launcher.os.path, 'lexists', return_value=False):
                    reason = launcher._watch(None, mock.Mock(), 0, 'trial', limits, [],
                                             wake=wait if use_events else None)
                self.assertEqual(reason, 'timed-out')
                self.assertEqual(waits, [0.5, 0.125])

    def test_exit_seen_after_a_slow_disk_check_does_not_trigger_a_stop(self):
        # A scan may finish after the deadline even when the child has already exited.
        done = False

        def measure(_directory):
            nonlocal done
            done = True
            return 0

        with mock.patch.object(launcher, '_leader_exited', side_effect=lambda *_: done), \
                mock.patch.object(launcher.time, 'monotonic', side_effect=lambda: 2 if done else 0.5), \
                mock.patch.object(launcher, '_directory_size', side_effect=measure), \
                mock.patch.object(launcher, 'DISK_INTERVAL', 0.5), \
                mock.patch.object(launcher.os.path, 'lexists', return_value=False):
            reason = launcher._watch(None, mock.Mock(), 0, 'trial', dict(wall_seconds=1, disk_bytes=1024), [])
        self.assertIsNone(reason)

    def test_extra_cancel_checks_do_not_multiply_process_or_disk_scans(self):
        tick = 0
        sweeper = mock.Mock()

        def poll(_exited, timeout=0):
            nonlocal tick
            if timeout:
                self.assertAlmostEqual(timeout, 0.05)
                tick += 1
            return False

        with mock.patch.object(launcher, '_leader_exited', side_effect=poll), \
                mock.patch.object(launcher.time, 'monotonic', side_effect=lambda: tick / 20), \
                mock.patch.object(launcher.os.path, 'lexists', side_effect=lambda _: tick >= 105), \
                mock.patch.object(launcher, '_directory_size', return_value=0) as disk, \
                mock.patch.object(launcher, 'CANCEL_INTERVAL', 0.05):
            reason = launcher._watch(None, sweeper, 0, 'trial', GENEROUS, [])
        self.assertEqual(reason, 'cancelled')
        self.assertEqual(sweeper.scan.call_args_list, [mock.call(children_only=True)] * 10)
        disk.assert_called_once_with('trial')


class LauncherCase(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.multiple(launcher, **FAST)
        patcher.start()
        self.addCleanup(patcher.stop)
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name)
        self.directory = self.scratch / 'run'
        self.directory.mkdir()
        self.run_id = 'test-' + uuid.uuid4().hex
        self.addCleanup(_kill_run, self.run_id)
        self.handlers = (signal.getsignal(signal.SIGINT), signal.getsignal(signal.SIGTERM))

    def script(self, body):
        path = self.scratch / f'command-{uuid.uuid4().hex[:8]}.py'
        path.write_text(textwrap.dedent(body))
        return path

    def env(self):
        return {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LANG': 'C.UTF-8',
                'PYTHONDONTWRITEBYTECODE': '1'}

    def run_script(self, body, *, limits=GENEROUS, on_tick=None, args=(), fast_cancel=False):
        outcome = launcher.run([sys.executable, str(self.script(body)), *args],
                               cwd=str(self.scratch), env=self.env(), run_id=self.run_id,
                               directory=str(self.directory), limits=limits, on_tick=on_tick, fast_cancel=fast_cancel)
        self.assertEqual(_carriers(self.run_id), [], 'a process of the run outlived run()')
        self.assertEqual(_zombie_children(), [], 'run() left a zombie child')
        self.assertEqual((signal.getsignal(signal.SIGINT), signal.getsignal(signal.SIGTERM)),
                         self.handlers, 'signal handlers were not restored')
        self.assertFalse((self.directory / launcher.DESCRIPTION_FILE).exists(),
                         'the description file outlived the run')
        return outcome

    def log(self, name):
        return (self.directory / f'{name}.log').read_text()

    def wait_for(self, path, timeout=10):
        deadline = time.monotonic() + timeout
        while not path.exists() or not path.read_text().strip():
            if time.monotonic() > deadline:
                self.fail(f'{path.name} was never written')
            time.sleep(0.01)
        return int(path.read_text())


class RunTests(LauncherCase):
    def test_success_logs_and_environment(self):
        outcome = self.run_script('''
            import json, os, sys
            print('hello out')
            print('hello err', file=sys.stderr)
            print(json.dumps(sorted(os.environ)))
            print(os.environ['TULDOK_RUN_ID'])
            print(sys.stdin.read() == '')
        ''')
        self.assertEqual(outcome.state, 'succeeded')
        self.assertEqual(outcome.exit_status, 0)
        self.assertEqual(outcome.strays, 0)
        self.assertGreater(outcome.bytes, 0)
        lines = self.log('stdout').splitlines()
        self.assertEqual(lines[0], 'hello out')
        self.assertEqual(json.loads(lines[1]), sorted([*self.env(), 'TULDOK_RUN_ID']))
        self.assertEqual(lines[2], self.run_id)
        self.assertEqual(lines[3], 'True')
        self.assertEqual(self.log('stderr'), 'hello err\n')

    def test_logs_are_appended(self):
        (self.directory / 'stdout.log').write_text('earlier\n')
        self.run_script('print("later")')
        self.assertEqual(self.log('stdout'), 'earlier\nlater\n')

    def test_new_session(self):
        self.run_script('import os; print(os.getsid(0) == os.getpid())')
        self.assertEqual(self.log('stdout'), 'True\n')

    def test_non_zero_exit(self):
        outcome = self.run_script('import sys; sys.exit(3)')
        self.assertEqual((outcome.state, outcome.exit_status), ('failed', 3))
        self.assertIsNone(outcome.problem)

    def test_failed_command_reports_storage_without_private_log_text(self):
        outcome = self.run_script("raise OSError(28, 'No space left on device', 'private-model')")
        self.assertEqual((outcome.state, outcome.exit_status), ('failed', 1))
        self.assertIn('storage space', outcome.problem)
        self.assertNotIn('private-model', outcome.problem)
        self.assertIn('private-model', self.log('stderr'))

    def test_warning_before_signal_does_not_establish_allocation_failure(self):
        outcome = self.run_script("""
            import os, signal, sys
            print("MemoryError", file=sys.stderr, flush=True)
            os.kill(os.getpid(), signal.SIGTERM)
        """)
        self.assertEqual((outcome.state, outcome.exit_status), ('failed', -signal.SIGTERM))
        self.assertIsNone(outcome.problem)

    def test_command_cannot_finish_late_inside_the_first_poll(self):
        # Restore the ordinary poll interval instead of the fast test fixture.
        with mock.patch.object(launcher, 'WATCH_INTERVAL', 0.5):
            outcome = self.run_script("""
                import time
                from pathlib import Path
                time.sleep(0.25)
                Path("late").touch()
            """, limits={'wall_seconds': 0.1, 'disk_bytes': 10 ** 9})
        self.assertFalse((self.scratch / 'late').exists())
        self.assertEqual(outcome.state, 'timed-out')

    def test_wall_time_limit(self):
        started = time.monotonic()
        outcome = self.run_script('import time; time.sleep(30)',
                                  limits={'wall_seconds': 0.3, 'disk_bytes': 10 ** 9})
        self.assertEqual(outcome.state, 'timed-out')
        self.assertEqual(outcome.exit_status, -signal.SIGTERM)
        self.assertLess(time.monotonic() - started, 5)

    def test_disk_limit(self):
        outcome = self.run_script(f'''
            import os, time
            os.makedirs({str(self.directory / 'output' / 'deep')!r})
            with open({str(self.directory / 'output' / 'deep' / 'big')!r}, 'wb') as file:
                file.write(b'x' * 100000)
            time.sleep(30)
        ''', limits={'wall_seconds': 30, 'disk_bytes': 50000})
        self.assertEqual(outcome.state, 'over-disk')
        self.assertGreaterEqual(outcome.bytes, 100000)

    def test_disk_over_at_exit_is_not_success(self):
        outcome = self.run_script(f'''
            with open({str(self.directory / 'big')!r}, 'wb') as file:
                file.write(b'x' * 100000)
        ''', limits={'wall_seconds': 30, 'disk_bytes': 50000})
        self.assertEqual((outcome.state, outcome.exit_status), ('over-disk', 0))

    def test_cancel_seen_by_custodian_prevents_even_a_short_command(self):
        (self.directory / launcher.CANCEL_FILE).touch()
        for fast in (False, True):
            with self.subTest(fast=fast):
                result = self.run_script("open('started', 'w').close()", fast_cancel=fast)
                self.assertEqual((result.state, result.exit_status), ('cancelled', None))
                self.assertEqual((result.seconds, result.strays), (0, 0))
                self.assertFalse((self.scratch / 'started').exists())
                self.assertFalse((self.directory / 'stdout.log').exists())
                self.assertIsNone(launcher.termination_hint(self.directory))

    def test_pending_signal_during_custodian_startup_prevents_spawn(self):
        with mock.patch.object(launcher.subprocess, 'Popen') as spawn:
            result = launcher._supervise([], self.scratch, self.env(), self.run_id,
                                         self.directory, GENEROUS, [signal.SIGTERM])
        spawn.assert_not_called()
        self.assertEqual((result.state, result.exit_status), ('cancelled', None))

    def test_cancel_file(self):
        def tick(elapsed):
            if elapsed > 0.2:
                (self.directory / 'cancel').touch()
        outcome = self.run_script('import time; time.sleep(30)', on_tick=tick)
        self.assertEqual(outcome.state, 'cancelled')

    def test_trial_cancel_precedes_slow_parent_tick_and_reaps_the_child(self):
        ticks = []
        with mock.patch.object(launcher, 'WATCH_INTERVAL', 4.0):
            outcome = self.run_script(f'''
                from pathlib import Path
                import os, time
                if os.fork() == 0:
                    Path({str(self.directory / 'cancel')!r}).touch()
                time.sleep(30)
            ''', on_tick=ticks.append, fast_cancel=True)
        self.assertEqual(outcome.state, 'cancelled')
        self.assertEqual(ticks, [])

    def test_on_tick_is_given_elapsed_seconds(self):
        seen = []
        self.run_script('import time; time.sleep(0.3)', on_tick=seen.append)
        self.assertTrue(seen)
        self.assertEqual(seen, sorted(seen))

    def test_on_tick_exception_stops_the_run(self):
        def tick(elapsed):
            if elapsed > 0.1:
                raise RuntimeError('tick failed')
        pid_file = self.scratch / 'pid'
        with self.assertRaisesRegex(RuntimeError, 'tick failed'):
            launcher.run([sys.executable, str(self.script(f'''
                import os, time
                open({str(pid_file)!r}, 'w').write(str(os.getpid()))
                time.sleep(30)
            '''))], cwd=str(self.scratch), env=self.env(), run_id=self.run_id,
                directory=str(self.directory), limits=GENEROUS, on_tick=tick)
        self.assertEqual(_carriers(self.run_id), [])
        self.assertEqual(_zombie_children(), [])
        self.assertEqual((signal.getsignal(signal.SIGINT), signal.getsignal(signal.SIGTERM)), self.handlers)

    def test_command_ignoring_sigterm_is_killed_after_grace(self):
        started = time.monotonic()
        outcome = self.run_script('''
            import signal, time
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            time.sleep(30)
        ''', limits={'wall_seconds': 0.3, 'disk_bytes': 10 ** 9})
        self.assertEqual(outcome.state, 'timed-out')
        self.assertEqual(outcome.exit_status, -signal.SIGKILL)
        self.assertGreaterEqual(time.monotonic() - started, 0.3 + FAST['STOP_GRACE'])

    def test_child_outliving_the_command_is_a_stray(self):
        pid_file = self.scratch / 'pid'
        outcome = self.run_script(f'''
            import os, time
            if os.fork() == 0:
                open({str(pid_file)!r}, 'w').write(str(os.getpid()))
                time.sleep(30)
                os._exit(0)
            while not os.path.exists({str(pid_file)!r}):
                time.sleep(0.01)
        ''')
        self.assertEqual(outcome.state, 'succeeded')
        self.assertEqual(outcome.strays, 1)
        self.assertFalse(_alive(int(pid_file.read_text())))

    def test_grandchild_in_own_session_ignoring_sigterm(self):
        pid_file = self.scratch / 'pid'
        body = f'''
            import os, signal, sys, time
            if os.fork() == 0:
                os.setsid()
                if os.fork() == 0:
                    signal.signal(signal.SIGTERM, signal.SIG_IGN)
                    open({str(pid_file)!r} + '.tmp', 'w').write(str(os.getpid()))
                    os.rename({str(pid_file)!r} + '.tmp', {str(pid_file)!r})
                    time.sleep(30)
                os._exit(0)
            os.wait()
            while not os.path.exists({str(pid_file)!r}):
                time.sleep(0.01)
            if sys.argv[1] == 'stay':
                time.sleep(30)
        '''
        for mode, state in (('exit', 'succeeded'), ('stay', 'timed-out')):
            with self.subTest(mode=mode):
                pid_file.unlink(missing_ok=True)
                outcome = self.run_script(body, args=(mode,),
                                          limits={'wall_seconds': 1.0, 'disk_bytes': 10 ** 9})
                self.assertEqual(outcome.state, state)
                grandchild = int(pid_file.read_text())
                self.assertFalse(_alive(grandchild))
                if mode == 'exit':
                    self.assertEqual(outcome.strays, 1)

    def test_sigterm_to_launcher_cancels_and_caller_continues(self):
        # A fixed timer can fire before forwarding is installed and terminate
        # the entire suite. Signal only a dedicated caller, after its command runs.
        command = """
            from pathlib import Path
            import sys, time
            Path(sys.argv[1]).write_text("1")
            time.sleep(30)
        """
        caller = textwrap.dedent(f"""
            import signal, sys
            sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})
            from test_tuldok_project_launcher import RunTests

            case = RunTests()
            case.setUp()
            try:
                outcome = case.run_script({command!r}, args=(sys.argv[1],))
                case.assertEqual(outcome.state, 'cancelled')
                case.assertEqual(outcome.exit_status, -signal.SIGTERM)
            finally:
                case.doCleanups()
        """)
        for signum in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(signal=signum.name):
                ready = self.scratch / signum.name
                with subprocess.Popen([sys.executable, '-c', caller, str(ready)]) as process:
                    try:
                        self.wait_for(ready)
                        process.send_signal(signum)
                        self.assertEqual(process.wait(timeout=15), 0)
                    finally:
                        if process.poll() is None:
                            process.kill()

    def test_run_from_another_thread(self):
        results = []
        thread = threading.Thread(target=lambda: results.append(launcher.run(
            [sys.executable, '-c', 'print(1)'], cwd=str(self.scratch), env=self.env(),
            run_id=self.run_id, directory=str(self.directory), limits=GENEROUS)))
        thread.start()
        thread.join(30)
        self.assertEqual(results[0].state, 'succeeded')
        self.assertEqual(_zombie_children(), [])

    def test_run_id_prefix_is_not_a_match(self):
        neighbour = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'],
                                     env={**self.env(), 'TULDOK_RUN_ID': self.run_id + 'x'})
        self.addCleanup(neighbour.wait)
        self.addCleanup(neighbour.kill)
        outcome = self.run_script('print(1)')
        self.assertEqual((outcome.state, outcome.strays), ('succeeded', 0))
        self.assertIsNone(neighbour.poll())

    def custodian_with_failing_prctl(self, option, argument):
        """Run the custodian in a process whose prctl(option, argument) fails; return run()'s result."""
        description = self.directory / launcher.DESCRIPTION_FILE
        launcher._write_description(str(description), [sys.executable, '-c', 'print(1)'],
                                    str(self.scratch), self.env(), self.run_id, str(self.directory), GENEROUS)
        subprocess.run([sys.executable, '-c', textwrap.dedent(f'''
            import sys
            sys.path.insert(0, {str(ROOT)!r})
            from tuldok_project import launcher
            real = launcher._prctl
            def failing(option, argument):
                if (option, argument) == ({option}, {argument}):
                    raise OSError(1, 'refused')
                return real(option, argument)
            launcher._prctl = failing
            sys.exit(launcher._custodian_main([{str(description)!r}]))
        ''')], check=True, timeout=30)
        self.assertFalse(description.exists())
        return launcher._read_outcome(str(self.directory / launcher.OUTCOME_FILE), 0, self.run_id,
                                      str(self.directory), time.monotonic())

    def test_subreaper_failure_refuses_to_run(self):
        with self.assertRaisesRegex(OSError, 'refused'):
            self.custodian_with_failing_prctl(launcher.PR_SET_CHILD_SUBREAPER, 1)
        self.assertFalse((self.directory / 'stdout.log').exists())

    def test_pdeathsig_failure_in_command_raises(self):
        with self.assertRaises(subprocess.SubprocessError):
            self.custodian_with_failing_prctl(launcher.PR_SET_PDEATHSIG, int(signal.SIGKILL))
        self.assertEqual(self.log('stdout'), '')
        self.assertEqual(_carriers(self.run_id), [])

    def test_missing_program_raises(self):
        with self.assertRaises(FileNotFoundError):
            launcher.run([str(self.scratch / 'no-such-program')], cwd=str(self.scratch), env=self.env(),
                         run_id=self.run_id, directory=str(self.directory), limits=GENEROUS)
        self.assertEqual(_zombie_children(), [])
        self.assertFalse((self.directory / launcher.DESCRIPTION_FILE).exists())

    def test_description_file_is_private(self):
        path = self.scratch / 'description.json'
        launcher._write_description(str(path), ['true'], str(self.scratch), {'SECRET': 'x'},
                                    self.run_id, str(self.directory), GENEROUS)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_exited_double_fork_intermediate_leaves_no_zombie(self):
        daemon_file, background_file = self.scratch / 'daemon', self.scratch / 'background'
        outcome = self.run_script(f'''
            import os, time
            if os.fork() == 0:          # the intermediate: leaves the session, forks, exits at once
                os.setsid()
                if os.fork() == 0:
                    open({str(daemon_file)!r} + '.tmp', 'w').write(str(os.getpid()))
                    os.rename({str(daemon_file)!r} + '.tmp', {str(daemon_file)!r})
                    time.sleep(30)
                os._exit(0)
            if os.fork() == 0:          # a plain background child
                open({str(background_file)!r} + '.tmp', 'w').write(str(os.getpid()))
                os.rename({str(background_file)!r} + '.tmp', {str(background_file)!r})
                time.sleep(30)
                os._exit(0)
            while not (os.path.exists({str(daemon_file)!r}) and os.path.exists({str(background_file)!r})):
                time.sleep(0.01)
        ''')  # the intermediate is never waited for: it is a zombie when the command exits
        self.assertEqual((outcome.state, outcome.strays), ('succeeded', 2))
        self.assertFalse(_alive(int(daemon_file.read_text())))
        self.assertFalse(_alive(int(background_file.read_text())))

    def test_callers_own_child_keeps_its_exit_status(self):
        own = subprocess.Popen([sys.executable, '-c', 'import time, sys; time.sleep(0.3); sys.exit(7)'])
        self.addCleanup(own.kill)
        outcome = launcher.run([sys.executable, '-c', 'import time; time.sleep(1.0)'],
                               cwd=str(self.scratch), env=self.env(), run_id=self.run_id,
                               directory=str(self.directory), limits=GENEROUS)
        self.assertEqual(outcome.state, 'succeeded')
        self.assertEqual(_zombie_children(), [own.pid])  # exited during the run, and still ours to wait on
        self.assertEqual(own.wait(5), 7)
        self.assertEqual(_zombie_children(), [])

    def test_caller_killed_mid_run_is_stopped_by_custodian(self):
        started_file = self.scratch / 'started'
        command = self.script(f'''
            import time
            open({str(started_file)!r}, 'w').write('1')
            time.sleep(30)
        ''')
        caller = subprocess.Popen([sys.executable, '-c', textwrap.dedent(f'''
            import sys
            sys.path.insert(0, {str(ROOT)!r})
            from tuldok_project import launcher
            for name, value in {FAST!r}.items():
                setattr(launcher, name, value)
            launcher.run([sys.executable, {str(command)!r}], cwd={str(self.scratch)!r},
                         env={self.env()!r}, run_id={self.run_id!r}, directory={str(self.directory)!r},
                         limits={GENEROUS!r})
        ''')])
        self.addCleanup(caller.wait)
        self.addCleanup(caller.kill)
        deadline = time.monotonic() + 20
        while not started_file.exists():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.01)
        caller.kill()
        caller.wait()
        outcome_file = self.directory / launcher.OUTCOME_FILE
        while not outcome_file.exists():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.02)
        self.assertEqual(json.loads(outcome_file.read_text())['state'], 'cancelled')
        self.assertEqual(_carriers(self.run_id), [])

    def test_custodian_killed_mid_run(self):
        pid_file = self.scratch / 'pid'

        def kill_custodian(elapsed):
            if elapsed > 0.3 and pid_file.exists():
                for pid in _children():
                    try:
                        with open(f'/proc/{pid}/cmdline', 'rb') as file:
                            if b'tuldok_project.launcher' in file.read():
                                os.kill(pid, signal.SIGKILL)
                    except OSError:
                        pass
        outcome = self.run_script(f'''
            import os, time
            if os.fork() == 0:
                os.setsid()  # out of the group, and with no parent-death signal of its own
                open({str(pid_file)!r} + '.tmp', 'w').write(str(os.getpid()))
                os.rename({str(pid_file)!r} + '.tmp', {str(pid_file)!r})
                time.sleep(30)
                os._exit(0)
            time.sleep(30)
        ''', on_tick=kill_custodian)
        self.assertEqual(outcome.state, 'unknown')
        self.assertIsNone(outcome.exit_status)
        self.assertIn('custodian ended without an outcome', outcome.problem)
        self.assertGreaterEqual(outcome.strays, 1)
        self.assertFalse(_alive(int(pid_file.read_text())))

    def test_bad_arguments(self):
        good = dict(cwd=str(self.scratch), env=self.env(), run_id=self.run_id,
                    directory=str(self.directory), limits=GENEROUS)
        for change in ({'limits': {'wall_seconds': 0, 'disk_bytes': 1}},
                       {'limits': {'wall_seconds': 1, 'disk_bytes': 1.5}},
                       {'limits': {'wall_seconds': 1}},
                       {'run_id': ''}, {'run_id': 'a=b'},
                       {'directory': str(self.scratch / 'missing')}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                launcher.run([sys.executable, '-c', 'print(1)'], **{**good, **change})


class StrayTests(LauncherCase):
    def start_outside(self, run_id):
        process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'],
                                   env={**self.env(), 'TULDOK_RUN_ID': run_id})
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return process

    def test_strays_and_stop_strays(self):
        process = self.start_outside(self.run_id)
        deadline = time.monotonic() + 10
        while process.pid not in launcher.strays(self.run_id):  # environ is set at exec
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.01)
        self.assertEqual(launcher.strays(self.run_id), [process.pid])
        result = launcher.stop_strays(self.run_id)
        self.assertEqual(result, {'killed': 1, 'remaining': []})
        self.assertEqual(process.wait(5), -signal.SIGKILL)
        self.assertEqual(launcher.strays(self.run_id), [])

    def test_read_only_check_filters_nonmembers_and_rechecks_live_matches(self):
        me = os.getpid()
        pids = [me + n for n in (7, 6, 5, 4, 3, 2, 1, 0)]
        calls = []

        def carries(pid, needle, uid):
            self.assertEqual(needle, f'{launcher.RUN_ID_VARIABLE}={self.run_id}'.encode())
            self.assertEqual(uid, os.getuid())
            calls.append(pid)
            return pid != me + 1 and (pid != me + 2 or calls.count(pid) == 1)

        def status(pid):
            self.assertIn(pid, calls)
            if pid == me + 3:
                return None
            return ({me + 4: 'Z', me + 5: 'X'}.get(pid, 'S'), 0, 0, 0)

        with mock.patch.object(launcher, '_pids', return_value=pids), \
                mock.patch.object(launcher, '_stat', side_effect=status) as read, \
                mock.patch.object(launcher, '_carries', side_effect=carries):
            self.assertEqual(launcher.strays(self.run_id), [me + 6, me + 7])
        self.assertNotIn(me, calls)
        self.assertNotIn(mock.call(me + 1), read.call_args_list)
        self.assertEqual(calls.count(me + 2), 2)

    def test_prefix_and_extension_do_not_match(self):
        longer = self.start_outside(self.run_id + 'c')
        self.addCleanup(_kill_run, self.run_id + 'c')
        deadline = time.monotonic() + 10
        while longer.pid not in launcher.strays(self.run_id + 'c'):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.01)
        self.assertEqual(launcher.strays(self.run_id), [])
        self.assertEqual(launcher.stop_strays(self.run_id), {'killed': 0, 'remaining': []})
        self.assertIsNone(longer.poll())

    def test_run_id_is_checked(self):
        for bad in ('', 'a\0b', 'a=b', 7):
            with self.subTest(run_id=bad), self.assertRaises(ValueError):
                launcher.strays(bad)


def event(**change):
    value = {'format': 'tuldok_progress_v1', 'stage': 'train', 'completed': 5, 'total': 10,
             'metrics': {'loss': 0.5}}
    value.update(change)
    return json.dumps(value)


class OutcomeTests(unittest.TestCase):
    def test_unverified_termination_hint_uses_only_bounded_non_success_fields(self):
        report = dict(self.success, state='cancelled', exit_status=-15, seconds=89.352)
        self.path.write_text(json.dumps(report))
        hint = launcher.termination_hint(self.directory)
        self.assertIn('Unverified', hint)
        self.assertIn('cancelled', hint)
        self.assertIn('signal 15', hint)
        self.assertIn('89.352 s', hint)
        self.path.write_text(json.dumps(dict(report, state='failed', problem='private', exit_status=1)))
        hint = launcher.termination_hint(self.directory)
        self.assertIn('exit code 1', hint)
        self.assertNotIn('private', hint)
        for change in (self.success, dict(extra=True), dict(state='unknown'), dict(exit_status=256),
                       dict(exit_status=-999), dict(seconds=True), dict(state=[]), dict(problem='private')):
            with self.subTest(change=change):
                self.path.write_text(json.dumps(dict(report, **change)))
                self.assertIsNone(launcher.termination_hint(self.directory))

    def test_hint_ignores_invalid_and_unsafe_records(self):
        for data in (b'[]', b'{', b'\xff', b'{"state":1,"state":1}', b'[' * 1200 + b']' * 1200,
                     b' ' * 65536 + json.dumps(dict(self.success, state='cancelled')).encode()):
            self.path.write_bytes(data)
            self.assertIsNone(launcher.termination_hint(self.directory))
        self.path.unlink()
        self.assertIsNone(launcher.termination_hint(self.directory))
        other = self.directory / 'another'
        other.write_text(json.dumps(dict(self.success, state='cancelled', exit_status=-15)))
        self.path.symlink_to(other)
        self.assertIsNone(launcher.termination_hint(self.directory))
        self.path.unlink()
        os.mkfifo(self.path)
        self.assertIsNone(launcher.termination_hint(self.directory))
        self.path.unlink()
        self.path.write_bytes(other.read_bytes())
        link = self.directory / 'linked'
        link.symlink_to(self.directory)
        self.assertIsNone(launcher.termination_hint(link))

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.directory = Path(scratch.name)
        self.path = self.directory / launcher.OUTCOME_FILE
        self.success = dict(state='succeeded', exit_status=0, seconds=0.1, bytes=1, strays=0, problem=None)

    def read(self, status=0):
        with mock.patch.object(launcher, 'stop_strays', return_value=dict(killed=0, remaining=[])) as sweep:
            result = launcher._read_outcome(self.path, status, 'isolated', self.directory, time.monotonic())
        self.assertEqual(sweep.call_count, int(result.state == 'unknown'))
        return result

    def test_missing_exit_status_requires_a_cancel_before_launch(self):
        stopped = dict(self.success, state='cancelled', exit_status=None, seconds=0)
        self.path.write_text(json.dumps(stopped))
        self.assertEqual(self.read().state, 'cancelled')
        for change in (dict(seconds=.1), dict(strays=1), dict(state='timed-out'), dict(problem='invalid')):
            with self.subTest(change=change):
                self.path.write_text(json.dumps(dict(stopped, **change)))
                self.assertEqual(self.read().state, 'unknown')

    def test_only_a_successful_custodian_can_publish_an_outcome(self):
        self.path.write_text(json.dumps(self.success))
        self.assertEqual(self.read().state, 'succeeded')
        for status in (2, 3, -signal.SIGKILL):
            with self.subTest(status=status):
                result = self.read(status)
                self.assertEqual(result.state, 'unknown')
                self.assertIsNone(result.exit_status)
                self.assertNotIn('storage space', result.problem)

    def test_contradictory_or_invalid_receipts_cannot_publish_success(self):
        for change in [dict(exit_status=1), dict(exit_status=None), dict(state='failed'),
                       dict(seconds=-1), dict(seconds=float('inf')), dict(bytes=-1), dict(strays=-1),
                       dict(problem='error'), dict(extra=True), dict(exit_status=False)]:
            with self.subTest(change=change):
                self.path.write_text(json.dumps(dict(self.success, **change)))
                self.assertEqual(self.read().state, 'unknown')
        for raw in ('{"exit_status":1,' + json.dumps(self.success)[1:], '[' * 2048, '{"error":{}}'):
            self.path.write_text(raw)
            self.assertEqual(self.read().state, 'unknown')


class ProgressTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.directory = Path(scratch.name)

    def write(self, name, data):
        (self.directory / f'{name}.log').write_bytes(data if type(data) is bytes else data.encode())

    def test_only_terminal_resource_errors_get_fixed_guidance(self):
        for line, hint in [('OSError: [Errno 28] private', 'storage space'),
                           ('OSError: [Errno 122] private', 'quota'),
                           ('OSError: [Errno 12] private', 'host memory'),
                           ('MemoryError', 'host memory'),
                           ('MemoryError: private', 'host memory'),
                           ("RuntimeError: DefaultCPUAllocator: can't allocate memory: private", 'host memory')]:
            with self.subTest(line=line):
                self.write('stderr', 'irrelevant\n' + line + '\n')
                message = launcher._resource_hint(self.directory)
                self.assertIn(hint, message)
                self.assertNotIn('private', message)
        for line in ['unexpected pos', 'RuntimeError: CUDA out of memory', 'torch.OutOfMemoryError: private',
                     'OSError: [Errno 280] unrelated', '  raise MemoryError', 'MemoryError\nValueError: private',
                     'OSError: [Errno 28] ignored\nRuntimeError: unrelated', b'\xffMemoryError',
                     b'X' + b'OSError: [Errno 28] '.ljust(launcher.LOG_TAIL, b'y')]:
            with self.subTest(line=str(line)[:24]):
                self.write('stderr', line)
                self.assertIsNone(launcher._resource_hint(self.directory))

    def test_resource_hint_never_follows_links_or_requires_logs(self):
        self.write('stdout', 'MemoryError')
        self.assertIsNone(launcher._resource_hint(self.directory))
        (self.directory / 'stderr.log').symlink_to('stdout.log')
        self.assertIsNone(launcher._resource_hint(self.directory))
        with mock.patch.object(launcher, '_tail', side_effect=OSError('read error')):
            self.assertIsNone(launcher._resource_hint(self.directory))

    def test_valid_event(self):
        self.write('stdout', 'starting\n' + event() + '\n' + 'plain text\n')
        self.write('stderr', 'a warning\n')
        result = launcher.progress(str(self.directory))
        self.assertEqual(result['event'], json.loads(event()))
        self.assertEqual(result['stderr'], 'a warning\n')
        self.assertEqual(result['stderr_bytes'], 10)
        self.assertEqual(result['stdout_bytes'], len(result['stdout']))

    def test_invalid_events_are_skipped(self):
        earlier = event(completed=1)
        for bad in (event(completed=11), event(stage='-bad'), event(total=1000001),
                    event(metrics={f'm{i}': 1 for i in range(9)}), event(completed=True),
                    event(extra=1), event(format='other'),
                    event()[:-1] + ', "stage": "x"}',
                    event(metrics={'loss': 1}).replace('1}', 'NaN}'), 'not json', '[]'):
            with self.subTest(line=bad):
                self.write('stdout', earlier + '\n' + bad + '\n')
                self.assertEqual(launcher.progress(str(self.directory))['event'], json.loads(earlier))

    def test_over_long_line_is_ignored(self):
        long_line = event(completed=9)[:-1] + ' ' * 4100 + '}'
        self.write('stdout', event() + '\n' + long_line + '\n')
        self.assertEqual(launcher.progress(str(self.directory))['event'], json.loads(event()))

    def test_incomplete_last_line_is_ignored(self):
        self.write('stdout', event() + '\n' + event(completed=9))
        self.assertEqual(launcher.progress(str(self.directory))['event'], json.loads(event()))

    def test_missing_logs(self):
        self.assertEqual(launcher.progress(str(self.directory)),
                         {'stdout': '', 'stderr': '', 'stdout_bytes': None, 'stderr_bytes': None,
                          'event': None})
        self.assertEqual(launcher.progress(str(self.directory / 'absent'))['event'], None)

    def test_symbolic_link_is_not_followed(self):
        target = self.directory / 'elsewhere.txt'
        target.write_text(event() + '\n')
        (self.directory / 'stdout.log').symlink_to(target)
        result = launcher.progress(str(self.directory))
        self.assertEqual((result['stdout'], result['stdout_bytes'], result['event']), ('', None, None))
        linked = self.directory.parent / (self.directory.name + '-link')
        linked.symlink_to(self.directory)
        self.addCleanup(linked.unlink)
        self.assertIsNone(launcher.progress(str(linked))['stdout_bytes'])

    def test_large_log_reads_only_the_tail(self):
        data = ('x' * 99 + '\n') * 20000 + event() + '\n'
        self.write('stdout', data)
        with mock.patch('os.pread', wraps=os.pread) as pread:
            result = launcher.progress(str(self.directory))
        self.assertTrue(all(call.args[1] <= 8192 for call in pread.call_args_list))
        self.assertEqual(result['stdout_bytes'], len(data))
        self.assertLessEqual(len(result['stdout'].encode()), 8192)
        self.assertEqual(result['event'], json.loads(event()))

    def test_cut_first_line_is_not_an_event(self):
        # The tail starts inside a long line whose remainder is itself a valid event.
        data = 'y' * 300 + event() + '\n' + 'z' * (8192 - len(event()) - 2) + '\n'
        self.assertEqual(len(data) - 8192, 300)  # the tail begins exactly at the '{'
        self.write('stdout', data)
        self.assertIsNone(launcher.progress(str(self.directory))['event'])

    def test_text_is_sanitised(self):
        self.write('stderr', b'ok\tline\n\x1b[31mred\x00\r\n\xff\xfe end\n')
        self.assertEqual(launcher.progress(str(self.directory))['stderr'],
                         'ok\tline\n[31mred\n�� end\n')


if __name__ == '__main__':
    unittest.main()
