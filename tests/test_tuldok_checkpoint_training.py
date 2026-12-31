"""Compare an uninterrupted CPU trajectory with explicit continuation through the real launcher."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import uuid

from tuldok_log import checkpoint_stop as protocol, checkpoints
from tuldok_project import checkpoint_stop, launcher

ROOT = Path(__file__).resolve().parents[1]
TRAIN = ROOT / 'examples/continuation/train.py'
FAULT = """
import runpy, sys, time, torch
from tuldok_log import Logger
mode = sys.argv.pop(1)
sys.argv.pop(0)
log = Logger.log
def interrupt(self, step, **values):
    log(self, step, **values)
    if step == 10:
        if mode == 'oom':
            raise torch.OutOfMemoryError('simulated allocation failure')
        time.sleep(40)
Logger.log = interrupt
runpy.run_path(sys.argv[0], run_name='__main__')
"""
EXIT_CALLER = """
import os, sys
from pathlib import Path
from tuldok_project import launcher
directory, run = sys.argv[1:3]
def exit_during_training(seconds):
    metrics = Path(directory, 'output/training/metrics.jsonl')
    if metrics.is_file() and len(metrics.read_text().splitlines()) >= 10:
        os._exit(72)
launcher.run(sys.argv[3:], cwd=os.getcwd(), env=dict(os.environ), directory=directory, run_id=run,
             limits={'wall_seconds': 60, 'disk_bytes': 32 * 1024 ** 2}, on_tick=exit_during_training)
"""


def trace(output):
    return [json.loads(line) for line in (output / 'trace.jsonl').read_text().splitlines()]


@unittest.skipUnless(importlib.util.find_spec('torch'), 'Run with CPU PyTorch.')
class Continuation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = dict(PATH=os.environ['PATH'], HOME=str(self.root), CUDA_VISIBLE_DEVICES='',
                        OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PYTHONPATH=str(ROOT))

    def launch(self, name, *args, fault=None):
        directory = self.root / name
        directory.mkdir()
        output = directory / 'output'
        output.mkdir()
        command = [sys.executable]
        if fault:
            command += ['-c', FAULT, fault]
        command += [str(TRAIN), '--output', str(output), *map(str, args)]
        run = uuid.uuid4().hex

        def cancel(seconds):
            metrics = output / 'training/metrics.jsonl'
            if fault == 'cancel' and metrics.is_file() and len(metrics.read_text().splitlines()) >= 10:
                (directory / launcher.CANCEL_FILE).touch()

        if fault == 'caller-exit':
            caller = subprocess.run([sys.executable, '-c', EXIT_CALLER, directory, run, *command],
                                    cwd=ROOT, env=self.env, timeout=75)
            self.assertEqual(caller.returncode, 72)
            path = directory / launcher.OUTCOME_FILE
            deadline = time.monotonic() + 20
            while not path.exists():
                self.assertLess(time.monotonic(), deadline, 'custodian did not record an outcome')
                time.sleep(.02)
            outcome = launcher.Outcome(**json.loads(path.read_text()))
        else:
            outcome = launcher.run(command, cwd=str(ROOT), env=self.env, directory=str(directory), run_id=run,
                                   limits={'wall_seconds': 60, 'disk_bytes': 32 * 1024 ** 2}, on_tick=cancel)
        state = {'cancel': 'cancelled', 'caller-exit': 'cancelled', 'oom': 'failed', None: 'succeeded'}[fault]
        self.assertEqual(outcome.state, state, (directory / 'stderr.log').read_text())
        self.assertEqual(outcome.strays, 0)
        if fault == 'oom':
            self.assertIn('simulated allocation failure', (directory / 'stderr.log').read_text())
        self.assertTrue(all(item.run_id == run for item in checkpoints.discover(output)))
        return output

    def compare_states(self, expected, actual):
        import torch

        def state(output, step):
            item = checkpoints.inspect_checkpoint(output, step)
            with checkpoints.open_checkpoint(output, step, identity=item.identity,
                                             compatibility=item.compatibility) as stream:
                return torch.load(stream, map_location='cpu', weights_only=True)

        def tensor_bytes(value):
            if isinstance(value, torch.Tensor):
                return value.reshape(-1).contiguous().view(torch.uint8)
            if isinstance(value, dict):
                return {key: tensor_bytes(item) for key, item in value.items()}
            if isinstance(value, list):
                return [tensor_bytes(item) for item in value]
            return value

        for step in (16, 24):
            a, b = state(expected, step), state(actual, step)
            self.assertEqual(a['updates'], step // 3)
            self.assertTrue(a['optimizer']['state'])
            self.assertGreater(a['scaler']['scale'], 8)
            self.assertEqual(all(g is None for g in a['gradients']), step == 24)
            torch.testing.assert_close(a, b, rtol=0, atol=0)
            torch.testing.assert_close(tensor_bytes(a), tensor_bytes(b), rtol=0, atol=0)

    def test_restore_in_flight_gradients_and_sample_stream_after_interruption(self):
        baseline = self.launch('baseline')
        self.assertEqual([item.step for item in checkpoints.discover(baseline)], [16, 24])
        reference = trace(baseline)
        self.assertEqual(len(reference), 24)
        for fault in ('cancel', 'oom', 'caller-exit'):
            with self.subTest(fault=fault):
                first = self.launch(fault, fault=fault)
                selected, = checkpoints.discover(first)
                self.assertEqual(selected.step, 8)
                self.assertEqual(trace(first), reference[:10])
                resumed = self.launch(fault + '-continued', '--resume-from', first, '--step', selected.step,
                                      '--identity', selected.identity)
                self.assertEqual(trace(resumed), reference[8:])
                self.compare_states(baseline, resumed)
                continued, final = checkpoints.discover(resumed)
                self.assertEqual(continued.parent, selected.identity)
                self.assertEqual(final.parent, continued.identity)
                self.assertEqual(checkpoints.discover(first), (selected,))
                report = json.loads((resumed / 'continuation.json').read_text())
                self.assertEqual(report['parent_run'], selected.run_id)
                self.assertEqual(report['parent_checkpoint'], selected.identity)
                self.assertEqual(report['restored_step'], 8)
                self.assertGreater(report['restore_seconds'], 0)
                print(f"{fault} lost {len(trace(first)) - selected.step} microbatches, "
                      f"restored in {report['restore_seconds']:.6f} s", flush=True)

    def test_request_at_publication_stops_before_the_next_microbatch(self):
        directory = self.root / 'registered'
        output = directory / 'output'
        output.mkdir(parents=True)
        run = uuid.uuid4().hex
        inject = """
import os, runpy, sys
from pathlib import Path
from tuldok_log import Logger, checkpoint_stop
publish = Logger.checkpoint
def request(self, *args, **kwargs):
    publish(self, *args, **kwargs)
    (Path(os.environ[checkpoint_stop.VARIABLE]) / checkpoint_stop.REQUEST).touch()
Logger.checkpoint = request
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        limits = dict(wall_seconds=60, disk_bytes=32 * 1024 ** 2)
        outcome = launcher.run([sys.executable, '-c', inject, str(TRAIN), '--output', str(output)],
                               cwd=str(ROOT), env={**self.env, protocol.VARIABLE: str(directory)},
                               directory=str(directory), run_id=run, limits=limits)
        verified = checkpoint_stop.check_exit(outcome, directory, output, run, disk_bytes=limits['disk_bytes'])
        self.assertEqual(verified.state, 'cancelled', verified.problem)
        self.assertEqual(len(trace(output)), 8)
        saved, = checkpoints.discover(output)
        self.assertEqual(saved.step, 8)
        child = self.launch('continued', '--resume-from', output, '--step', saved.step, '--identity', saved.identity)
        direct = self.launch('direct')
        self.assertEqual(trace(output) + trace(child), trace(direct))
        self.compare_states(child, direct)

    def test_rejected_selection_never_starts_new_training(self):
        source = self.launch('source', '--stop-after', 8)
        selected, = checkpoints.discover(source)
        for name, extra in [('incomplete', []), ('stale', ['--step', '8', '--identity', '0' * 64]),
                            ('changed', ['--step', '8', '--identity', selected.identity, '--seed', '72'])]:
            dest = self.root / name
            dest.mkdir()
            result = subprocess.run([sys.executable, TRAIN, '--output', dest, '--resume-from', source, *extra],
                                    env=self.env, timeout=60, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('resume', result.stderr.lower())
            self.assertEqual(list(dest.iterdir()), [])
