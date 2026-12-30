"""A real training command, CLI requests and an independently checked stop."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from test_tuldok_project_build_requests import REPOSITORY, RequestCase
from tuldok_log import checkpoints
from tuldok_project import builds, launcher, v1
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
