"""The optional record of where a call's time goes (tuldok_project/usage.py), and the page drawn from it."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
from tuldok_project import usage, usage_report  # noqa: E402


class Recorded(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.log = os.path.join(temporary.name, 'usage.jsonl')
        environment = patch.dict(os.environ, {usage.LOG_VARIABLE: self.log})
        environment.start()
        self.addCleanup(environment.stop)

    def lines(self):
        with open(self.log, encoding='utf-8') as lines:
            return [json.loads(line) for line in lines]


class Calls(Recorded):
    def test_nothing_is_made_or_timed_without_the_variable(self):
        for value in ('', 'relative/usage.jsonl'):
            with patch.dict(os.environ, {usage.LOG_VARIABLE: value}):
                with usage.call('app', 'project.map'):
                    self.assertIs(usage.stage('files'), usage._NOTHING)
        self.assertFalse(os.path.exists(self.log))

    def test_time_belongs_to_the_innermost_stage(self):
        with usage.call('app', 'project.map'):
            with usage.stage('files'):
                time.sleep(0.03)
                with usage.stage('database'):
                    time.sleep(0.06)
        [line] = self.lines()
        self.assertGreaterEqual(line['stages']['files'], 29)
        self.assertLess(line['stages']['files'], 59)
        self.assertGreaterEqual(line['stages']['database'], 59)
        self.assertLessEqual(sum(line['stages'].values()), line['ms'] + 0.2)
        self.assertEqual(stat.S_IMODE(os.stat(self.log).st_mode), 0o600)

    def test_a_failure_is_recorded_and_still_raised(self):
        with self.assertRaises(KeyError):
            with usage.call('app', 'project.map'):
                raise KeyError('secret text')
        self.assertEqual(self.lines()[0]['outcome'], 'failed')
        self.assertNotIn('secret', Path(self.log).read_text())

    def test_an_unwritable_log_costs_nobody_their_answer(self):
        os.mkdir(self.log)
        self.assertEqual(usage.command(lambda: 0), 0)

    def test_a_preexisting_shared_log_is_left_alone(self):
        path = Path(self.log)
        path.write_bytes(b'')
        path.chmod(0o644)
        self.assertEqual(usage.command(lambda: 0), 0)
        self.assertEqual(path.read_bytes(), b'')

    def test_a_pipe_without_a_reader_does_not_block_the_command(self):
        os.mkfifo(self.log, 0o600)
        result = subprocess.run([sys.executable, '-m', 'tuldok_project', '--help'],
                                cwd=ROOT, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_failed_rotation_does_not_close_an_unrelated_file(self):
        Path(self.log).touch(mode=0o600)
        real_open = os.open
        other = []

        def open_file(path, *args, **kwargs):
            if path == self.log and not os.path.exists(path):
                # Another request opens a file just before the new log fails to open.
                other.append(real_open(os.devnull, os.O_RDONLY))
                raise PermissionError(path)
            return real_open(path, *args, **kwargs)

        try:
            with patch.object(usage, 'MAX_BYTES', 1), patch.object(os, 'open', open_file):
                self.assertEqual(usage.command(lambda: 0), 0)
            self.assertEqual(len(other), 1)
            os.fstat(other[0])
        finally:
            for descriptor in other:
                try:
                    os.close(descriptor)
                except OSError:
                    pass

    def test_waiting_for_a_lock_is_told_apart(self):
        lock, held = usage.TimedLock(threading.Lock()), threading.Event()

        def hold():
            with lock:
                held.set()
                time.sleep(0.05)

        holder = threading.Thread(target=hold)
        holder.start()
        held.wait()
        with usage.call('app', 'project.map'), lock:
            pass
        holder.join()
        self.assertGreater(self.lines()[0]['stages']['waiting'], 20)

    def test_lines_of_overlapping_calls_do_not_mix_and_the_file_stays_bounded(self):
        def use(number):
            for _ in range(50):
                with usage.call('app', f'project.{number}'):
                    pass

        with patch.object(usage, 'MAX_BYTES', 20_000), ThreadPoolExecutor(8) as pool:
            list(pool.map(use, range(8)))
        self.assertLessEqual(os.path.getsize(self.log), 20_000 + 8 * 200)
        self.assertTrue(os.path.exists(self.log + '.1'))
        calls, skipped = usage_report.read(self.log)
        self.assertEqual(skipped, 0)
        self.assertTrue(calls)


class Commands(Recorded):
    def run_command(self, *arguments, **environment):
        known = {name: value for name, value in os.environ.items()
                 if name not in (*usage._AGENT_VARIABLES, *usage._SESSION_VARIABLES)}
        return subprocess.run([sys.executable, '-m', 'tuldok_project', *arguments], cwd=ROOT, env={**known, **environment},
                              stdin=subprocess.DEVNULL, capture_output=True, text=True)

    def test_a_command_answers_the_same_and_leaves_one_line_without_its_arguments(self):
        folder = os.path.join(os.path.dirname(self.log), 'private-name')
        os.mkdir(folder)
        plain = self.run_command('check', folder, **{usage.LOG_VARIABLE: ''})
        self.assertFalse(os.path.exists(self.log))
        recorded = self.run_command('check', folder, CLAUDECODE='1', CLAUDE_CODE_SESSION_ID='abc')
        self.assertEqual((plain.returncode, plain.stdout, plain.stderr),
                         (recorded.returncode, recorded.stdout, recorded.stderr))
        [line] = self.lines()
        self.assertEqual((line['surface'], line['name'], line['caller'], line['outcome']),
                         ('command', 'check', 'agent', 'refused' if plain.returncode else 'done'))
        self.assertGreater(line['stages']['startup'], 0)
        self.assertNotIn('private-name', Path(self.log).read_text())
        self.assertNotIn('abc', line['session'])

    def test_a_usage_error_keeps_its_status(self):
        self.assertEqual(self.run_command('no-such-command').returncode, 2)
        [line] = self.lines()
        self.assertEqual((line['name'], line['caller'], line['outcome']), ('unknown', 'script', 'refused'))

    def test_a_non_utf8_session_id_does_not_break_the_command(self):
        result = self.run_command('--help', CLAUDE_CODE_SESSION_ID=os.fsdecode(b'\xff'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.lines()[0]['session'])


class Page(Recorded):
    def test_a_missing_version_and_an_oversized_duration_are_skipped(self):
        with usage.call('app', 'project.map'):
            pass
        valid = self.lines()[0]
        missing = dict(valid)
        del missing['v']
        with open(self.log, 'a') as log:
            print(json.dumps(missing), file=log)
            print(json.dumps(dict(valid, ms=10**400)), file=log)
        calls, skipped = usage_report.read(self.log)
        self.assertEqual((len(calls), skipped), (1, 2))

    def test_only_whole_records_are_drawn_and_text_cannot_leave_the_data(self):
        with usage.call('app', '</script><b>'):
            usage.note(caller='agent')
        good = Path(self.log).read_text()
        bad = [good.replace('"agent"', '"robot"'), good.replace('"ms":', '"ms":-1'), good.replace('"v":1', '"v":2'),
               '[]\n', 'null\n', '{"v":1\n']
        Path(self.log).write_text(good + ''.join(bad))
        calls, skipped = usage_report.read(self.log)
        self.assertEqual((len(calls), skipped), (1, len(bad)))
        page = usage_report.page(calls, skipped)
        self.assertEqual(page.count('</script>'), 1)
        self.assertNotIn('/*DATA*/', page)

    def test_a_missing_log_is_said(self):
        with patch('sys.stderr'):
            self.assertEqual(usage_report.main([self.log]), 1)


if __name__ == '__main__':
    unittest.main()
