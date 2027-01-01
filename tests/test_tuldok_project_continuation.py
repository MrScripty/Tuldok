"""Reviewed continuation from a committed recipe in an isolated PostgreSQL project."""
import errno
from importlib import metadata
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from test_tuldok_project_build_requests import AGENT, REPOSITORY, RequestCase
from tuldok_log import checkpoints
from tuldok_project import builds, continuation, launcher, plan, training, v1
from tuldok_project.errors import ProjectError

FIT = 'recipes/fit-a'
TRAINER = f"""
import json
from pathlib import Path
import sys
sys.path.insert(0, {str(REPOSITORY)!r})
from tuldok_log import checkpoints

out = Path(sys.argv[sys.argv.index('--out') + 1])
if '--resume-from' not in sys.argv:
    for step in (2, 4):
        checkpoints.publish(out, step, lambda stream: stream.write(bytes([step])), compatibility='test')
    sys.exit(8)

source = Path(sys.argv[sys.argv.index('--resume-from') + 1])
step = int(sys.argv[sys.argv.index('--step') + 1])
identity = sys.argv[sys.argv.index('--identity') + 1]
item = checkpoints.inspect_checkpoint(source, step)
with checkpoints.open_checkpoint(source, step, identity=identity, compatibility='test') as stream:
    (out / 'weights.json').write_text(str(stream.read()[0]))
report = dict(parent_run=item.run_id, parent_checkpoint=identity, restored_step=step, restore_seconds=0.01)
(out / 'continuation.json').write_text(json.dumps(report))
"""


class Progress(unittest.TestCase):
    def test_history_omits_missing_and_contradictory_recovery_observations(self):
        observed = continuation._recovery
        self.assertEqual(observed(8, {}), {})
        sample = dict(staging_seconds=1, logged_step_gap=2, last_logged_step=10)
        for bad in [dict(last_logged_step=7), dict(last_logged_step=2**53),
                    dict(logged_step_gap=True), dict(logged_step_gap=3)]:
            self.assertEqual(observed(8, {**sample, **bad}), dict(staging_seconds=1))
        for bad in [None, 'text', dict(step=10, seconds=2), dict(step=11, seconds=0.5),
                    dict(step=True, seconds=2), dict(step=12, seconds=float('inf'))]:
            self.assertEqual(observed(8, dict(sample, first_after_parent=bad)), sample)
        for bad in [False, -1, '0', float('nan')]:
            self.assertEqual(observed(8, dict(staging_seconds=bad)), {})
            self.assertEqual(observed(8, dict(sample, logged_interval_seconds=bad)), sample)
        self.assertEqual(observed(10, dict(sample, logged_step_gap=0, logged_interval_seconds=1)),
                         dict(sample, logged_step_gap=0))

    def test_first_logged_steps_can_precede_the_first_poll(self):
        with tempfile.TemporaryDirectory() as root:
            logs = Path(root, 'training')
            logs.mkdir()
            path = logs / 'metrics.jsonl'
            path.write_bytes(b'{"step":8,"time":0}\n{"step":9,"time":0.2}\n{"step":10,"time":0.3}\n'
                             b'{"step":13,"time":0.6}\n{"step":19,"time":1}\n')
            seen = continuation.Progress(root, started=1, checkpoint=8, parent=10)
            with mock.patch.object(continuation.time, 'monotonic', return_value=5):
                seen.observe()
            self.assertEqual(seen.first_after_checkpoint, dict(step=19, seconds=4))
            self.assertEqual(seen.first_after_parent, seen.first_after_checkpoint)
            self.assertEqual(seen.first_logged(), (dict(step=9, log_seconds=.2), dict(step=13, log_seconds=.6)))

    def test_first_logged_stops_at_an_ambiguous_or_incomplete_prefix(self):
        with tempfile.TemporaryDirectory() as root:
            logs = Path(root, 'training')
            logs.mkdir()
            path = logs / 'metrics.jsonl'
            seen = continuation.Progress(root, started=1, checkpoint=8, parent=10)
            first = b'{"step":9,"time":0.2}\n'
            last = b'{"step":12,"time":1}\n'
            for invalid in [b'bad\n', b'{"step":10,"time":-1}\n', b'{"step":10,"time":0.1}\n',
                            b'{"step":9,"time":0.4}\n', b'{"step":8,"time":0.5}\n', b' ' * 65537 + last]:
                path.write_bytes(first + invalid + last)
                self.assertEqual(seen.first_logged(), (dict(step=9, log_seconds=.2), None))
            path.write_bytes(b'bad\n' + first + last)
            self.assertEqual(seen.first_logged(), (None, None))
            path.write_bytes(first + last[:-1])
            self.assertEqual(seen.first_logged(), (dict(step=9, log_seconds=.2), None))

    def test_first_logged_is_bounded_and_refuses_linked_metrics(self):
        with tempfile.TemporaryDirectory() as root:
            logs = Path(root, 'training')
            logs.mkdir()
            path = logs / 'metrics.jsonl'
            seen = continuation.Progress(root, started=1, checkpoint=8, parent=1500)
            with path.open('wb') as stream:
                for step in range(10000):
                    stream.write(json.dumps(dict(step=step, time=step)).encode() + b'\n')
            with mock.patch.object(os, 'pread', wraps=os.pread) as read:
                self.assertEqual(seen.first_logged(), (dict(step=9, log_seconds=9), None))
                self.assertEqual(read.call_count, 1)
                self.assertLessEqual(read.call_args.args[1], 128 * 1024)
            outside = Path(root, 'outside')
            path.rename(outside)
            path.symlink_to(outside)
            self.assertEqual(seen.first_logged(), (None, None))
            path.unlink()
            os.link(outside, path)
            self.assertEqual(seen.first_logged(), (None, None))
            path.unlink()
            os.mkfifo(path)
            self.assertEqual(seen.first_logged(), (None, None))

    def test_samples_ignore_partial_lines_and_stop_after_new_work(self):
        with tempfile.TemporaryDirectory() as root:
            logs = Path(root, 'training')
            logs.mkdir()
            path = logs / 'metrics.jsonl'
            seen = continuation.Progress(root, started=1, checkpoint=8, parent=10)
            for contents in [b'{"step":8,"time":0}\n', b'{"step":11,"time":1}', b'not json\n']:
                path.write_bytes(contents)
                seen.observe()
                self.assertIsNone(seen.first_after_checkpoint)
            with mock.patch.object(continuation.time, 'monotonic', side_effect=[5, 8]):
                path.write_bytes(b'{"step":10,"time":0.1}\n')
                seen.observe()
                self.assertIsNone(seen.first_after_parent)
                with path.open('ab') as stream:
                    stream.write(b'{"step":15,"time":0.4}\n')
                seen.observe()
            self.assertEqual(seen.first_after_checkpoint, dict(step=10, seconds=4))
            self.assertEqual(seen.first_after_parent, dict(step=15, seconds=7))
            with mock.patch.object(continuation, '_last_logged_step') as read:
                seen.observe()
                read.assert_not_called()


class Continuation(RequestCase):
    def interrupt(self, trainer=TRAINER, step=2, *, expected_state='failed'):
        self.write_code('train.py', trainer)
        self.commit('Checkpoint before interruption.')
        done = self.build(FIT)
        self.assertEqual(self.ran(done)[-1], (FIT, '', expected_state), done)
        run = self.runs(FIT)[0]
        self.source = Path(run['directory']) / 'output'
        item = checkpoints.inspect_checkpoint(self.source, step)
        self.payload = self.source / item.path
        self.selection = dict(run=run['id'], step=step, identity=item.identity)
        self.options = dict(targets=[FIT], continuation=self.selection)

    def review(self):
        with self.opened() as project:
            return plan.review(project, **self.options)

    def test_reviewed_worker_pins_an_older_step_and_preserves_parentage(self):
        self.interrupt(TRAINER.replace('restore_seconds=0.01', 'restore_seconds=0.01, construction_seconds=0.125'))
        served = self.service()
        reviewed = served.call('plan', self.options, AGENT, contract_version=2)
        self.assertEqual(reviewed['continuation'], self.selection)
        args = dict(self.options, review=reviewed['review'], client_key='f' * 32)
        asked = served.call('request_build', args, AGENT, contract_version=2)
        self.assertEqual(asked['state'], 'awaiting-approval')
        self.assertEqual(asked['covers']['continuation'], self.selection)
        [listed] = served.call('build_requests', {'state': 'awaiting-approval'}, AGENT)['requests']
        self.assertEqual(listed['continuation'], self.selection)
        self.assertNotIn('covers', listed)
        with self.assertRaises(ProjectError) as invalid:
            served.call('request_build', dict(args, continuation=None), AGENT, contract_version=2)
        self.assertEqual(invalid.exception.code, 'invalid')
        self.assertEqual(self.refused(served, 'request_build', {k: v for k, v in args.items()
                                                               if k != 'continuation'}, AGENT).code, 'conflict')
        self.call(served, 'approve_build', {'request': asked['id']})
        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'succeeded', done)
        self.assertEqual(served.call('request_build', args, AGENT, contract_version=2)['id'], asked['id'])
        child = self.call(served, 'run', {'run': self.runs(FIT)[0]['id']})
        self.assertEqual(child['continuation'], self.selection)
        self.assertEqual(child['restoration']['status'], 'confirmed')
        self.assertEqual(child['restoration']['restore_seconds'], 0.01)
        self.assertEqual(child['restoration']['construction_seconds'], 0.125)
        text = self.cli('run', self.folder, child['id']).stdout
        self.assertIn('trainer-reported construction', text)
        self.assertIn('0.125 s', text)
        self.assertIsNone(child['restoration']['logged_step_gap'])
        self.assertIsNone(child['restoration']['first_after_checkpoint'])
        self.assertIsNone(child['restoration']['first_after_parent'])
        self.assertEqual(child['restoration']['checkpoint_bytes'], 1)
        self.assertFalse(Path(child['directory'], 'resume').exists())
        self.assertEqual(Path(child['directory'], 'output', 'weights.json').read_text(), '2')
        self.assertEqual(self.payload.read_bytes(), b'\x02')
        self.assertEqual(self.build(FIT)['steps'], [])

    def test_changed_state_after_review_fails_before_launch(self):
        self.interrupt()
        made = self.review()
        self.payload.write_bytes(b'X')
        done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertFalse(done['ok'])
        self.assertIn('digest', done['steps'][0]['problem'])
        self.assertFalse(Path(done['steps'][0]['directory'], 'output', 'weights.json').exists())
        self.assertEqual(self.products(FIT), [])

    def test_logged_intervals_require_exact_ordered_boundaries(self):
        directory = self.temporary / 'training'
        directory.mkdir()
        path = directory / 'metrics.jsonl'
        start = b'{"step":2,"time":0.5}\n'
        end = b'{"step":8,"time":2}\n'
        for raw in [end, start + start + end, start + b'{}\n' + end,
                    start + b'{"step":5,"time":4}\n' + end,
                    start + b'{"step":9,"time":1}\n' + end,
                    start + b'{"step":4,"time":1}\n' * 12000 + end]:
            path.write_bytes(raw)
            report = dict(checkpoints=[dict(step=2, identity='test')])
            continuation.preview_gaps(report, self.temporary)
            self.assertEqual(report['checkpoints'][0]['logged_step_gap'], 6)
            self.assertIsNone(report['checkpoints'][0].get('logged_interval_seconds'))
        path.write_bytes(start + end + b'{"step":9')
        report = dict(checkpoints=[dict(step=i, identity='test') for i in (2, 4, 8)])
        with mock.patch.object(os, 'pread', wraps=os.pread) as read:
            continuation.preview_gaps(report, self.temporary)
            read.assert_called_once()
        self.assertEqual([c.get('logged_interval_seconds') for c in report['checkpoints']], [1.5, None, 0.])

    def test_preview_all_gaps_then_recheck_at_staging(self):
        self.interrupt()
        run = self.selection['run']
        args = ('run', self.folder, run)
        logs = self.source / 'training'
        logs.mkdir(exist_ok=True)
        path = logs / 'metrics.jsonl'
        path.write_bytes(b'{"step":2,"time":0.25}\n{"step":4,"time":0.5}\n{"step":7,"time":1}\n{"step":8')
        with mock.patch.object(continuation, '_metric_block', wraps=continuation._metric_block) as read:
            listed = training.recovery(training.Run(run, 'failed', self.source))
            read.assert_called_once()
            for state in ('running', 'queued', 'succeeded'):
                self.assertNotIn('last_logged_step', training.recovery(training.Run(run, state, self.source)))
            read.assert_called_once()
        checked = v1.verify_checkpoints(self.folder, run)
        for report in (listed, checked):
            self.assertEqual(report['last_logged_step'], 7)
            self.assertEqual({c['step']: c['logged_step_gap'] for c in report['checkpoints']}, {2: 5, 4: 3})
            self.assertEqual({c['step']: c['logged_interval_seconds'] for c in report['checkpoints']},
                             {2: 0.75, 4: 0.5})
        self.assertRegex(self.cli(*args).stdout, r'latest logged interval\s+0.5 s')
        self.assertIn('logged interval 0.75 s', self.cli(*args, '--verify-checkpoints').stdout)
        self.assertRegex(self.cli(*args).stdout, r'latest logged gap\s+3')
        self.assertIn('logged gap 5', self.cli(*args, '--verify-checkpoints').stdout)
        made = self.review()
        self.assertIn('5 steps behind the last logged step (7)', ' '.join(made['notes']))
        self.assertIn('Logged interval 0.75 s', ' '.join(made['notes']))
        self.assertEqual(made.review['continuation'], self.selection)
        path.write_bytes(b'{"step":2,"time":0.25}\n{"step":8,"time":2}\n')
        result = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertTrue(result['ok'], result)
        with self.opened() as project:
            report = builds.run_details(project, result['steps'][0]['run_id'])['restoration']
        self.assertEqual((report['last_logged_step'], report['logged_step_gap']), (8, 6))
        self.assertEqual(report['logged_interval_seconds'], 1.75)

    def test_preview_distinguishes_zero_from_a_missing_invalid_or_earlier_log(self):
        self.interrupt()
        run = self.selection['run']
        logs = self.source / 'training'
        logs.mkdir(exist_ok=True)
        path = logs / 'metrics.jsonl'
        for contents in (None, b'{"step":7,"time":1}\nnull\n'):
            if contents:
                path.write_bytes(contents)
            report = v1.verify_checkpoints(self.folder, run)
            self.assertIsNone(report.get('last_logged_step'))
            self.assertTrue(all(c.get('logged_step_gap') is None for c in report['checkpoints']))
            self.assertIn('Logged step gap unknown', ' '.join(self.review()['notes']))
        path.write_bytes(b'{"step":2,"time":0}\n')
        latest, earlier = v1.verify_checkpoints(self.folder, run)['checkpoints']
        self.assertIsNone(latest['logged_step_gap'])
        self.assertEqual(earlier['logged_step_gap'], 0)
        self.assertIn('logged gap unknown', self.cli('run', self.folder, run, '--verify-checkpoints').stdout)
        self.assertIn('0 steps behind', ' '.join(self.review()['notes']))

    def test_exit_during_first_write_leaves_no_continuation_to_offer(self):
        self.write_code('train.py', TRAINER.split("if '--resume-from'")[0] + """
import os

def stop(stream):
    stream.write(b'partial')
    stream.flush()
    os._exit(7)

checkpoints.publish(out, 8, stop, compatibility='test')
""")
        self.commit('Exit partway through the first checkpoint.')
        self.assertEqual(self.ran(self.build(FIT))[-1], (FIT, '', 'failed'))
        run, = self.runs(FIT)
        args = ('run', self.folder, run['id'], '--verify-checkpoints')
        result = self.cli(*args)
        self.assertEqual(result.returncode, 1)
        self.assertIn('1 unpublished write entry', result.stdout)
        self.assertNotIn('tu plan ', result.stdout)
        report = v1.verify_checkpoints(self.folder, run['id'])
        self.assertEqual(report['status'], 'empty')
        self.assertEqual(report['unpublished_writes'], 1)
        self.assertEqual(report['checkpoints'], [])
        self.assertEqual(self.products(FIT), [])

    def test_audit_pins_only_intact_saves_and_never_starts_a_build(self):
        self.interrupt()
        run = self.selection['run']
        before = self.runs(FIT)
        latest = checkpoints.inspect_checkpoint(self.source, 4)
        self.assertEqual(v1.verify_checkpoints(self.folder, run)['status'], 'verified')
        (self.source / 'checkpoints-v1' / ('.writing-' + 'e' * 32)).mkdir()
        (self.source / latest.path).write_bytes(b'X')
        ordinary = self.cli('run', self.folder, run, '--json')
        self.assertEqual(json.loads(ordinary.stdout)['recovery']['status'], 'listed')
        self.assertNotIn('checkpoint_check', json.loads(ordinary.stdout))
        args = ('run', self.folder, run[:10], '--verify-checkpoints')
        result = self.cli(*args, '--json')
        self.assertEqual(result.returncode, 1, result.stderr)
        row = json.loads(result.stdout)
        self.assertNotIn('recovery', row)
        report = v1.verify_checkpoints(self.folder, run[:10])
        self.assertEqual(row['checkpoint_check'], report)
        self.assertEqual(report['unpublished_writes'], 1)
        self.assertEqual(v1.capabilities()['verify_checkpoints']['format'], report['format'])
        self.assertEqual(report['run'], run)
        self.assertEqual(report['status'], 'incomplete')
        self.assertEqual(report['checkpoints'][0], dict(step=4, status='invalid'))
        self.assertEqual(report['checkpoints'][1]['identity'], self.selection['identity'])
        text = self.cli(*args)
        self.assertEqual(text.returncode, 1)
        self.assertNotIn(latest.identity, text.stdout)
        self.assertIn('1 unpublished write entry', text.stdout)
        self.assertNotIn('--continue-at', text.stdout)
        preview, = [shlex.split(line) for line in text.stdout.splitlines() if line.startswith('tu plan ')]
        self.assertEqual(preview[-4:], ['--continue-from', run, '2', self.selection['identity']])
        self.assertEqual(self.cli(*preview[1:]).returncode, 0)
        self.assertEqual(self.runs(FIT), before)
        review = self.review()
        self.payload.write_bytes(b'Z')
        self.assertNotIn('tu plan ', self.cli(*args).stdout)
        failed = builds.execute(self.folder, review, confirm=lambda _: True)
        self.assertIn('digest', failed['steps'][0]['problem'])
        self.assertFalse(failed['ok'])
        self.assertFalse(self.products(FIT))

    def test_python_preview_and_submission_keep_the_same_selection(self):
        self.interrupt()
        with v1.Project(self.folder, request=True) as client:
            made = client.plan(FIT, continuation=self.selection)
            asked = client.submit(made, key='a' * 32)
            self.assertEqual(asked['state'], 'awaiting-approval')
            self.assertEqual(client.submit(made, key='a' * 32)['id'], asked['id'])
            preview = client.status(asked['id'], preview=True)['preview']
            self.assertEqual(preview['continuation'], self.selection)
            self.assertTrue(any(self.selection['identity'] in text for text in preview['notes']))
            later = checkpoints.inspect_checkpoint(self.source, 4)
            made['continuation'].update(step=4, identity=later.identity)
            with self.assertRaisesRegex(ProjectError, 'changed'):
                client.submit(made, key='b' * 32)

    def test_missing_acknowledgement_refuses_product(self):
        self.interrupt(TRAINER.split('report =')[0] + """
from tuldok_log import Logger
with Logger(out) as log:
    log.log(5, loss=0.5)
""")
        done = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertFalse(done['ok'])
        self.assertIn('continuation.json', done['steps'][0]['problem'])
        with self.opened() as project:
            row = builds.run_details(project, done['steps'][0]['run_id'])
        self.assertEqual(row['restoration']['status'], 'unconfirmed')
        self.assertIsNone(row['restoration']['restore_seconds'])
        self.assertNotIn('first_after_checkpoint', row['restoration'])
        self.assertNotIn('first_after_parent', row['restoration'])
        self.assertEqual(self.products(FIT), [])

    def test_changed_staged_state_refuses_product_and_preserves_parent(self):
        self.interrupt(TRAINER + "(source / item.path).write_bytes(b'X')\n")
        done = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertFalse(done['ok'])
        self.assertIn('digest', done['steps'][0]['problem'])
        self.assertEqual(self.payload.read_bytes(), b'\x02')
        self.assertEqual(self.products(FIT), [])

    def test_changed_stage_cannot_seed_a_descendant_after_success_or_failure(self):
        self.interrupt(TRAINER + """
checkpoints.publish(out, 6, lambda f: f.write(b'6'), compatibility='test', parent=item)
(source / item.path).write_bytes(b'X')
sys.exit(9 if step == 2 else 0)
""")
        parent = self.selection['run']
        for step in (2, 4):
            original = checkpoints.inspect_checkpoint(self.source, step)
            self.options['continuation'] = dict(run=parent, step=step, identity=original.identity)
            attempt = builds.execute(self.folder, self.review(), confirm=lambda _: True)['steps'][0]
            self.assertEqual(attempt['state'], 'failed')
            with self.opened() as project:
                row = builds.run_details(project, attempt['run_id'])
            self.assertEqual(row['restoration']['status'], 'damaged')
            self.assert_earlier_attempt_hint(attempt['run_id'], parent)
            self.assertIsNone(row['restoration']['restore_seconds'])
            self.assertEqual(row['exit_status'], 9 if step == 2 else 0)
            if step == 2:
                self.assertIn('9', row['problem'])
            child = checkpoints.inspect_checkpoint(Path(attempt['directory']) / 'output', 6)
            self.options['continuation'] = dict(run=attempt['run_id'], step=6, identity=child.identity)
            with self.subTest(step=step), self.assertRaisesRegex(ProjectError, 'staged checkpoint'):
                self.review()
            self.assertEqual((self.source / original.path).read_bytes(), bytes([step]))
        self.assertEqual(self.products(FIT), [])

    def assert_earlier_attempt_hint(self, child, parent):
        before = self.runs(FIT)
        shown = self.cli('run', self.folder, child)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('contents unchecked', shown.stdout)
        self.assertNotIn('--continue-at', shown.stdout)
        hint, = [line for line in shown.stdout.splitlines() if line.startswith('tu run ')]
        self.assertEqual(shlex.split(hint), ['tu', 'run', str(self.folder), parent])
        earlier = self.cli(*shlex.split(hint)[1:])
        self.assertEqual(earlier.returncode, 0, earlier.stderr)
        plan_hint, = [line for line in earlier.stdout.splitlines() if line.startswith('tu plan ')]
        preview = self.cli(*shlex.split(plan_hint)[1:], '--json')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        selected = json.loads(preview.stdout)['continuation']
        self.assertEqual((selected['run'], selected['step']), (parent, 4))
        self.assertEqual(before, self.runs(FIT))

    def test_no_continuation_preview_without_a_later_checkpoint(self):
        self.interrupt(TRAINER + """
checkpoints.publish(out, step, lambda f: f.write(b'2'), compatibility='test')
sys.exit(9)
""")
        child = builds.execute(self.folder, self.review(), confirm=lambda _: True)['steps'][0]
        shown = self.cli('run', self.folder, child['run_id'])
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertRegex(shown.stdout, r'restoration +confirmed\n')
        self.assertNotIn('--continue-at', shown.stdout)
        self.assertIn('No listed checkpoint is later than the restored step.', shown.stdout)
        checked = self.cli('run', self.folder, child['run_id'], '--verify-checkpoints')
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertNotIn('tu plan ', checked.stdout)
        self.assertIn('Inspect the earlier attempt', checked.stdout)

    def test_wrong_confirmation_cannot_be_continued_again(self):
        self.interrupt(TRAINER.replace('restored_step=step', 'restored_step=True') +
                       "checkpoints.publish(out, 6, lambda f: f.write(b'6'), compatibility='test', parent=item)\n")
        done = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertFalse(done['ok'])
        child = done['steps'][0]
        self.assert_earlier_attempt_hint(child['run_id'], self.selection['run'])
        item = checkpoints.inspect_checkpoint(Path(child['directory']) / 'output', 6)
        self.options['continuation'] = dict(run=child['run_id'], step=6, identity=item.identity)
        with self.assertRaisesRegex(ProjectError, 'continuation.json'):
            self.review()
        self.assertEqual(self.products(FIT), [])

    def test_ordinary_retry_starts_an_independent_attempt(self):
        self.interrupt()
        retry = self.build(FIT)['steps'][0]
        self.assertEqual(retry['state'], 'failed')
        with self.opened() as project:
            row = builds.run_details(project, retry['run_id'])
        self.assertNotIn('continuation', row)
        self.assertNotIn('restoration', row)
        self.assertNotIn('--resume-from', row['argv'])

    def test_interrupted_continuation_can_supply_a_later_checkpoint(self):
        self.interrupt(TRAINER + """
if step == 2:
    checkpoints.publish(out, 6, lambda f: f.write(b'\\x06'), compatibility='test', parent=item)
    sys.exit(9)
""")
        failed = builds.execute(self.folder, self.review(), confirm=lambda _: True)['steps'][0]
        self.assertEqual(failed['state'], 'failed')
        checkpoint = checkpoints.inspect_checkpoint(Path(failed['directory']) / 'output', 6)
        self.assertEqual(checkpoint.parent, self.selection['identity'])
        self.options['continuation'] = dict(run=failed['run_id'], step=6, identity=checkpoint.identity)
        finished = builds.execute(self.folder, self.review(), confirm=lambda _: True)['steps'][0]
        self.assertEqual(finished['state'], 'succeeded', finished)
        with self.opened() as project:
            self.assertEqual(builds.run_details(project, finished['run_id'])['continuation'],
                             self.options['continuation'])
            self.assertEqual(builds.run_details(project, failed['run_id'])['continuation'], self.selection)

    def score_after_two_stops(self):
        trainer = TRAINER.replace('str(stream.read()[0])', "json.dumps({'constant': stream.read()[0]})")
        self.interrupt(trainer + """
if step == 2:
    checkpoints.publish(out, 6, lambda f: f.write(b'\\x06'), compatibility='test', parent=item)
    sys.exit(9)
""")
        middle = builds.execute(self.folder, self.review(), confirm=lambda _: True)['steps'][0]
        checkpoint = checkpoints.inspect_checkpoint(Path(middle['directory']) / 'output', 6)
        later = dict(run=middle['run_id'], step=6, identity=checkpoint.identity)
        self.options['continuation'] = later
        last = builds.execute(self.folder, self.review(), confirm=lambda _: True)['steps'][0]
        self.assertEqual(last['state'], 'succeeded', last)
        self.build_all()
        return middle['run_id'], later, last['run_id']

    def test_score_trace_uses_the_original_subject_and_full_recipe_id(self):
        middle, _, finished = self.score_after_two_stops()
        first = self.selection['run']
        scores = {r['subject']: r for r in self.runs('benchmarks/score')}
        score = scores['fit-a']
        control = self.temporary/'control.jsonl'
        rows = [json.dumps(dict(step=i, sample=i*2))+'\n' for i in range(1, 11)]
        control.write_text(''.join(rows))
        traces = {row['id']: Path(row['directory'])/'output/trace.jsonl' for row in self.runs(FIT)}
        for run, lines in [(first, rows[:3]), (middle, rows[2:8]), (finished, rows[6:])]:
            traces[run].write_text(''.join(lines))
        original = v1.check_restart_trace(self.folder, finished, control, through=10)
        self.assertNotIn('score', original)
        self.write_code('train.py', TRAINER.split("if '--resume-from'")[0] +
                        """(out / 'weights.json').write_text('{"constant": 0}')""")
        self.commit('Replace the scored model with a different fit.')
        self.build_all()
        self.assertNotEqual(self.runs(FIT)[0]['id'], finished)
        before = self.runs()

        def check(selector):
            return v1.check_restart_trace(self.folder, selector, control, through=10)

        expected = dict(original, score=dict(run=score['id'], reference='benchmarks/score', subject='fit-a',
                                             commit=score['commit'], fit=finished))
        self.assertEqual(check(score['id'][:12]), expected)
        args = ('run', self.folder, score['id'], '--check-trace', control, '10')
        self.assertEqual(json.loads(self.cli(*args, '--json').stdout), expected)
        text = self.cli(*args).stdout
        for word in (score['id'], 'fit-a', finished):
            self.assertIn(word, text)
        with self.assertRaisesRegex(ProjectError, 'recipe'):
            check(scores['zero']['id'])
        self.assertEqual(self.runs(), before)
        for link in (None, finished[:12], first, scores['zero']['id']):
            inputs = dict(score['inputs'])
            if link:
                inputs['{recipe}'] = dict(inputs['{recipe}'], run_id=link)
            else:
                del inputs['{recipe}']
            with self.opened() as project:
                project._execute('UPDATE {schema}.runs SET inputs = %s::jsonb WHERE id = %s',
                                 (json.dumps(inputs), score['id']))
            with self.subTest(link=link), self.assertRaises(ProjectError):
                check(score['id'])

    def test_restart_trace_follows_both_selections_and_finds_superseded_work(self):
        middle, later, finished = self.score_after_two_stops()
        first = self.selection['run']
        traces = {row['id']: Path(row['directory'])/'output/trace.jsonl' for row in self.runs(FIT)}
        rows = [json.dumps(dict(step=i, offsets=[i, i+1], loss=1.0/i))+'\n' for i in range(1, 11)]
        control = self.temporary/'control.jsonl'
        control.write_text(''.join(rows))
        traces[first].write_text(''.join(rows[:3]))
        traces[middle].write_text(''.join(rows[2:8]))
        traces[finished].write_text(''.join(rows[6:]))
        args = ('run', self.folder, finished, '--check-trace', control, '10')
        report = v1.check_restart_trace(self.folder, finished[:12], control, through=10)
        self.assertEqual([item['run'] for item in report['attempts']], [first, middle, finished])
        self.assertEqual([item['selected'] for item in report['attempts']], [self.selection, later, None])
        self.assertEqual(report['repeated'], 3)
        self.assertEqual(report['status'], 'exact')
        good = self.cli(*args, '--json')
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(json.loads(good.stdout), report)
        traces[middle].write_text(''.join(rows[2:7])+json.dumps(dict(step=8, offsets=[8, 9], loss=1.0))+'\n')
        bad = self.cli(*args, '--json')
        self.assertEqual(bad.returncode, 3, bad.stderr)
        mismatch = json.loads(bad.stdout)
        self.assertTrue(mismatch['retained_match'])
        self.assertEqual(mismatch['first_mismatch'], dict(run=middle, step=8, fields=['loss'], retained=False))
        self.assertIsNone(mismatch['first_retained_mismatch'])
        score = next(r['id'] for r in self.runs('benchmarks/score') if r['subject'] == 'fit-a')
        scored = v1.check_restart_trace(self.folder, score, control, through=10)
        self.assertEqual(scored['first_mismatch'], mismatch['first_mismatch'])
        self.assertTrue(scored['retained_match'])
        console = self.cli(*args).stdout
        self.assertIn(middle, console)
        self.assertIn('Retained steps agree', console)
        original = traces[finished].read_bytes()
        traces[finished].write_text(''.join(rows[6:9])+json.dumps(dict(step=10, offsets=[2], loss=0.1))+'\n')
        both = self.cli(*args, '--json')
        self.assertEqual(both.returncode, 3)
        self.assertEqual(json.loads(both.stdout)['first_retained_mismatch'],
                         dict(run=finished, step=10, fields=['offsets'], retained=True))
        self.assertIn('First retained mismatch at step 10', self.cli(*args).stdout)
        traces[finished].write_bytes(original)
        allowed = self.cli(*args, '--trace-tolerance', 'loss', '1', '0', '--json')
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertEqual(json.loads(allowed.stdout)['status'], 'within-tolerance')
        tolerance = ('--trace-tolerance', 'loss', '1', '0')
        for invalid in ((*args[:-1], '0'), (*args[:-1], '-1'), (*args[:-1], '1.5'), (*args, *tolerance, *tolerance),
                        (*args[:3], *tolerance), (*args, '--check-trace', control, '10')):
            result = self.cli(*invalid, '--json')
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(result.stdout, '')
        for more in (('--trace-tolerance', 'offsets', '1', '0'), ('--logs',), ('--lineage',)):
            error = self.cli(*args, *more, '--json')
            self.assertNotEqual(error.returncode, 0)
            self.assertEqual(error.stdout, '')
        (traces[middle].parent/'continuation.json').write_text('{}')
        with self.assertRaisesRegex(ProjectError, middle):
            v1.check_restart_trace(self.folder, finished, control, through=10)
        stale = self.cli('run', self.folder, score, '--check-trace', control, '10', '--json')
        self.assertEqual(stale.returncode, 1)
        self.assertEqual(stale.stdout, '')
        self.assertIn(middle, stale.stderr)
        self.assertIn('continuation.json', stale.stderr)

    def test_scored_cases_follow_both_checkpoint_selections(self):
        middle, later, finished = self.score_after_two_stops()
        # Keep the real selection and status. Fix observations independently of polling speed.
        for run, last, gap, seconds in [(finished, 8, 2, 3.25), (middle, 2, 0, 0)]:
            sample = dict(last_logged_step=last, logged_step_gap=gap, staging_seconds=0,
                          logged_interval_seconds=gap * 0.25,
                          first_after_parent=dict(step=last+1, seconds=seconds, extra='private'))
            with self.opened() as project:
                project._execute('UPDATE {schema}.runs SET restoration = restoration || %s::jsonb WHERE id = %s',
                                 (json.dumps(sample), run))
        before = self.runs()
        self.payload.unlink()  # Reading history must not depend on retained payloads.
        with v1.Project(self.folder) as project:
            page = project.compare('score', 'zero', 'fit-a', 'error')
        fit = next(r for r in page['comparison']['lineage'] if r['reference'] == FIT)
        self.assertEqual(fit['run'], finished)
        history = fit['checkpoint_history']
        self.assertEqual(history['state'], 'complete')
        self.assertEqual([{k: s[k] for k in self.selection} for s in history['selections']], [later, self.selection])
        self.assertEqual([s['restoration'] for s in history['selections']], ['confirmed', 'confirmed'])
        for i, (last, gap, seconds) in enumerate([(8, 2, 3.25), (2, 0, 0)]):
            self.assertEqual(history['selections'][i]['recovery'], dict(
                last_logged_step=last, logged_step_gap=gap, logged_interval_seconds=gap * 0.25,
                staging_seconds=0, first_after_parent=dict(step=last+1, seconds=seconds)))
        self.assertTrue(all('checkpoint_history' not in r for r in page['lineage']))
        scored = page['comparison']['lineage'][0]['run']
        args = ('run', self.folder, scored, '--lineage')
        result = json.loads(self.cli(*args, '--json').stdout)
        rows = result['lineage']['runs']
        self.assertEqual(next(r for r in rows if r['reference'] == FIT)['checkpoint_history'], history)
        self.assertFalse({later['run'], self.selection['run']} & {r['run'] for r in rows})
        cases = self.cli('cases', self.folder, 'score', '--subject', 'fit-a', '--metric', 'error')
        for output in (cases, self.cli(*args)):
            self.assertEqual(output.returncode, 0, output.stderr)
            self.assertIn('Logged step gap 2', output.stdout)
            self.assertIn('First log past parent at step 9 after 3.25 s from staging', output.stdout)
            self.assertIn('Logged step gap 0', output.stdout)
            for selection in (later, self.selection):
                self.assertIn(selection['run'], output.stdout)
                self.assertIn(selection['identity'], output.stdout)
        self.assertEqual(self.runs(), before)

        self.write_code('train.py', TRAINER.split("if '--resume-from'")[0] +
                        """(out / 'weights.json').write_text('{"constant": 0}')""")
        self.commit('Replace the fit with an uninterrupted trainer.')
        self.build_all()
        with v1.Project(self.folder) as project:
            current = project.compare('score', 'fit-a', 'zero', 'error')
        self.assertNotEqual(current['lineage'][0]['run'], scored)
        self.assertTrue(all('checkpoint_history' not in r for r in current['lineage']))
        historical = json.loads(self.cli(*args, '--json').stdout)
        self.assertEqual(historical['lineage'], result['lineage'])
        with mock.patch.object(checkpoints, '_audit_state', side_effect=AssertionError):
            self.assertEqual(v1.verify_restores(self.folder, current['lineage'][0]['run'])['status'], 'empty')
        prior = v1.verify_restores(self.folder, scored)
        self.assertEqual(prior['status'], 'incomplete')
        self.assertEqual(prior['checks'][0]['fit'], finished)

    def test_check_scored_restores_verifies_only_selected_steps_and_rechecks_bytes(self):
        middle, later, finished = self.score_after_two_stops()
        with v1.Project(self.folder) as project:
            score = project.compare('score', 'fit-a', 'zero', 'error')['lineage'][0]['run']
        runs = self.runs()
        # A newer save unrelated to this score has been damaged.
        (self.payload.parent.parent / 'step-4' / 'state').write_bytes(b'!')
        report = v1.verify_restores(self.folder, score[:10])
        with mock.patch.object(checkpoints, '_PARALLEL_BYTES', 1), \
                mock.patch.object(os, 'sched_getaffinity', return_value={0, 1}):
            self.assertEqual(v1.verify_restores(self.folder, score), report)
        self.assertEqual(report['format'], v1.capabilities()['verify_restores']['format'])
        self.assertEqual((report['run'], report['status']), (score, 'verified'))
        self.assertEqual([(row['fit'], row['child'], row['run'], row['step'], row['identity'],
                           row['status'], row['bytes']) for row in report['checks']], [
            (finished, finished, middle, 6, later['identity'], 'verified', 1),
            (finished, middle, self.selection['run'], 2, self.selection['identity'], 'verified', 1)])
        args = ('run', self.folder, score, '--verify-restores')
        result = self.cli(*args, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['restore_check'], report)
        with mock.patch.object(checkpoints, '_AUDIT_BYTES', 1):
            limited = v1.verify_restores(self.folder, score)
            self.assertEqual(limited['status'], 'incomplete')
            self.assertEqual([r['status'] for r in limited['checks']], ['verified', 'over-budget'])
        before = self.payload.stat()
        self.payload.write_bytes(b'x')
        os.utime(self.payload, ns=(before.st_atime_ns, before.st_mtime_ns))
        damaged = self.cli(*args)
        self.assertEqual(damaged.returncode, 1, damaged.stderr)
        self.assertIn(self.selection['run'], damaged.stdout)
        self.assertIn('invalid', damaged.stdout)
        self.assertIn('incomplete', damaged.stdout)
        self.payload.unlink()
        self.assertEqual(v1.verify_restores(self.folder, score)['checks'][1]['status'], 'invalid')
        self.payload.parent.rename(self.payload.parent.with_name('retired'))
        self.assertEqual(v1.verify_restores(self.folder, score)['checks'][1]['status'], 'unavailable')
        self.assertEqual(self.runs(), runs)

    def test_restore_check_binds_confirmation_for_each_child(self):
        from tuldok_project import checkpoint_selections

        middle, _, finished = self.score_after_two_stops()
        score = next(r['id'] for r in self.runs('benchmarks/score') if r['subject'] == 'fit-a')
        proofs = {row['id']: Path(row['directory'])/'output/continuation.json' for row in self.runs(FIT)}
        before = self.runs()

        def check():
            return v1.verify_restores(self.folder, score)

        clean = check()
        args = ('run', self.folder, score, '--verify-restores')
        proof = proofs[middle]
        saved = proof.read_bytes()
        proof.unlink()
        missing = check()
        self.assertEqual(missing['status'], 'incomplete')
        self.assertEqual([r['confirmation'] for r in clean['checks']], ['matched', 'matched'])
        self.assertEqual([r['confirmation'] for r in missing['checks']], ['matched', 'unavailable'])
        self.assertEqual(missing['checks'][1]['restoration'], 'confirmed')
        self.assertEqual(missing['checks'][1]['status'], 'verified')
        result = self.cli(*args)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('confirmation unavailable', result.stdout)
        self.assertIn(middle, result.stdout)
        self.assertEqual(json.loads(self.cli(*args, '--json').stdout)['restore_check'], missing)
        for replacement in (b'{}', b'[]', b'x'*4097, proofs[finished].read_bytes(),
                            json.dumps(dict(json.loads(saved), restored_step=True)).encode()):
            proof.write_bytes(replacement)
            self.assertEqual(check(), missing)
        proof.unlink()
        target = self.temporary/'receipt'
        target.write_bytes(saved)
        proof.symlink_to(target)
        self.assertEqual(check(), missing)
        proof.unlink()
        proof.write_bytes(saved)
        original = checkpoint_selections.verify_selections

        def replace_during_hash(jobs):
            target.replace(proof)
            return original(jobs)

        with mock.patch.object(checkpoint_selections, 'verify_selections', replace_during_hash):
            changed = check()
        self.assertEqual(changed['status'], 'incomplete')
        self.assertEqual([r['confirmation'] for r in changed['checks']], ['matched', 'changed'])
        self.assertEqual(check(), clean)
        self.assertEqual(self.runs(), before)

    def test_restore_check_rejects_partial_and_unconfirmed_histories(self):
        middle, _, finished = self.score_after_two_stops()
        with mock.patch.object(continuation, 'MAX_SELECTIONS', 1), \
                mock.patch.object(checkpoints, '_audit_state', side_effect=AssertionError):
            report = v1.verify_restores(self.folder, finished)
            self.assertEqual(report['status'], 'incomplete')
            self.assertEqual(report['issues'], [{'fit': finished, 'state': 'truncated'}])
            self.assertEqual(report['checks'], [])
        with self.opened() as project:
            project._execute('UPDATE {schema}.runs SET restoration = NULL WHERE id = %s', (middle,))
        report = v1.verify_restores(self.folder, finished)
        self.assertEqual(report['status'], 'incomplete')
        self.assertEqual(report['checks'][1]['restoration'], 'unrecorded')
        self.assertEqual(report['checks'][1]['confirmation'], 'unavailable')
        with self.opened() as project:
            project._execute('UPDATE {schema}.runs SET restoration = NULL WHERE id = %s', (finished,))
        self.assertEqual(v1.verify_restores(self.folder, finished)['issues'][0]['state'], 'unavailable')

    def test_history_bounds_and_inconsistent_selections(self):
        middle, later, finished = self.score_after_two_stops()
        with self.opened() as project:
            def inspect():
                producer = dict(run=finished, reference=FIT)
                continuation.describe_history(project, [producer])
                return producer['checkpoint_history']

            history = inspect()
            with mock.patch.object(continuation, 'MAX_SELECTIONS', 1):
                self.assertEqual(inspect(), dict(state='truncated', selections=history['selections'][:1]))
            project._execute('UPDATE {schema}.runs SET restoration = NULL WHERE id = %s', (middle,))
            self.assertEqual(inspect()['selections'][1]['restoration'], 'unrecorded')
            self.assertNotIn('recovery', inspect()['selections'][1])
            for bad in [dict(self.selection, run='0' * 32), dict(self.selection, run=finished),
                        dict(self.selection, run=middle), dict(self.selection, step=6),
                        dict(self.selection, identity='malformed'), dict(self.selection, parent_commit='0' * 40)]:
                with self.subTest(bad=bad):
                    project._execute('UPDATE {schema}.runs SET continuation = %s::jsonb WHERE id = %s',
                                     (json.dumps(bad), middle))
                    self.assertEqual(inspect(), dict(state='unavailable', selections=history['selections'][:1]))
            for report in [None, dict(status='damaged'), dict(status='unconfirmed'),
                           dict(status='confirmed', checkpoint_work=dict(later, identity='0' * 64))]:
                with self.subTest(report=report):
                    project._execute('UPDATE {schema}.runs SET restoration = %s::jsonb WHERE id = %s',
                                     (json.dumps(report) if report else None, finished))
                    self.assertEqual(inspect(), dict(state='unavailable', selections=[]))
            project._execute("UPDATE {schema}.runs SET continuation = '42'::jsonb WHERE id = %s", (finished,))
            self.assertEqual(inspect(), dict(state='unavailable', selections=[]))

    def test_cancel_a_restart_before_staging_or_launch(self):
        self.interrupt()
        original_copy = checkpoints.stage_checkpoint
        verify = builds._Build._verify_inputs
        for when in ('start', 'copy', 'inputs'):
            with self.subTest(when=when):
                def cancel(run):
                    with self.opened() as project:
                        self.assertEqual(builds.cancel(project, run)['state'], 'running')

                def event(kind, item):
                    if kind == 'start':
                        current.append(item['run_id'])
                        if when == 'start':
                            cancel(item['run_id'])

                def copy(*args):
                    original_copy(*args)
                    if when == 'copy':
                        cancel(current[0])

                def check(builder, project, prepared, **options):
                    verify(builder, project, prepared, **options)
                    if when == 'inputs' and 'staged_checkpoint' in prepared:
                        builds.cancel(project, prepared['id'])

                current = []
                with mock.patch.object(checkpoints, 'stage_checkpoint', side_effect=copy) as copied, \
                        mock.patch.object(builds._Build, '_verify_inputs', check), \
                        mock.patch.object(launcher, 'run', wraps=launcher.run) as launch:
                    result = builds.execute(self.folder, self.review(), confirm=lambda _: True, on_event=event)
                step, = result['steps']
                self.assertEqual(copied.call_count, int(when != 'start'))
                self.assertEqual(launch.call_count, 0)
                self.assertFalse(result['ok'])
                self.assertEqual(step['state'], 'cancelled')
                self.assertIn('No command started', step['problem'])
                self.assertNotIn('GPU', step['problem'])
                with self.opened() as project:
                    row = builds.run_details(project, step['run_id'])
                self.assertEqual(row['continuation'], self.selection)
                self.assertIsNone(row['exit_status'])
                self.assertEqual(row['restoration']['status'], 'not-staged' if when == 'start' else 'unconfirmed')
                self.assertIsNone(row['restoration']['restore_seconds'])
                self.assertFalse(Path(step['directory'], 'resume').exists())
                self.assertFalse(Path(step['directory'], 'stdout.log').exists())
                self.assertEqual(self.payload.read_bytes(), b'\x02')
                self.assertFalse(self.products(FIT))
        self.assertTrue(builds.execute(self.folder, self.review(), confirm=lambda _: True)['ok'])

    def test_cancel_while_verifying_a_retained_copy_skips_the_next_copy(self):
        self.interrupt()
        item = checkpoints.inspect_checkpoint(self.source, 2)
        staged = self.temporary / 'resume'
        prepared = dict(directory=self.temporary, checkpoint=(self.source, staged, item),
                        retained=(self.source, item), limits={'disk_bytes': 1 << 20})
        verify = continuation._check_copy

        def stop(*args):
            verify(*args)
            (self.temporary / launcher.CANCEL_FILE).touch()

        with mock.patch.object(continuation, '_check_copy', side_effect=stop):
            with self.assertRaises(launcher.CancelledBeforeLaunch):
                continuation.stage(prepared, self.temporary)
        self.assertEqual(prepared['restoration']['status'], 'not-staged')
        self.assertFalse(staged.exists())

    def test_disk_exhaustion_during_staging_is_retryable(self):
        self.interrupt()
        for code, overlap in ((errno.ENOSPC, False), (errno.EDQUOT, False), (errno.ENOSPC, True)):
            error = OSError(code, os.strerror(code), 'private-payload')
            copy = (os, 'pread') if overlap else (checkpoints.shutil, 'copyfileobj')
            with mock.patch.object(checkpoints, '_can_overlap', return_value=overlap), \
                    mock.patch.object(*copy, side_effect=error):
                failed = builds.execute(self.folder, self.review(), confirm=lambda _: True)['steps'][0]
            self.assertEqual(failed['state'], 'failed')
            self.assertIn('stage the checkpoint', failed['problem'])
            self.assertIn(f'[Errno {code}]', failed['problem'])
            self.assertIn('1-byte payload', failed['problem'])
            self.assertNotIn('private-payload', failed['problem'])
            with self.opened() as project:
                evidence = builds.run_details(project, failed['run_id'])['restoration']
            self.assertEqual(evidence['status'], 'not-staged')
            self.assertIsNone(evidence['verification_seconds'])
            self.assertFalse(Path(failed['directory'], 'resume').exists())
            self.assertEqual(self.payload.read_bytes(), b'\x02')
        self.assertTrue(builds.execute(self.folder, self.review(), confirm=lambda _: True)['ok'])

    def test_review_identifies_inherited_changes_without_exposing_values(self):
        with mock.patch.dict(os.environ, LOGNAME='private-before', USER='private-user'):
            os.environ.pop('TZ', None)
            self.interrupt()
            original = self.review()
            del os.environ['USER']
            os.environ.update(LOGNAME='private-after', TZ='private-zone')
            changed = self.review()
            with self.assertRaises(ProjectError) as refused:
                builds.execute(self.folder, original, confirm=lambda _: True)
        self.assertEqual(changed['review'], original['review'])
        self.assertEqual(refused.exception.code, 'stale')
        for message in (' '.join(changed['notes']), str(refused.exception)):
            for flag in ('added TZ', 'removed USER', 'changed LOGNAME'):
                self.assertIn(flag, message)
            self.assertNotIn('private-', message)
        self.assertEqual(len(self.runs(FIT)), 1)

    def test_recipe_override_is_independent_of_inherited_value(self):
        self.edit(FIT, lambda doc: doc['run'].update(env={'TZ': 'UTC'}))
        self.interrupt()
        with mock.patch.dict(os.environ, TZ='Etc/GMT+3'):
            made = self.review()
            self.assertNotIn('TZ', ' '.join(made['notes']))
            self.assertTrue(builds.execute(self.folder, made, confirm=lambda _: True)['ok'])

    def test_runtime_change_is_refused_before_launch(self):
        self.interrupt()
        made = self.review()
        with mock.patch.dict(os.environ, TZ='Etc/GMT+3'), self.assertRaisesRegex(ProjectError, 'runtime'):
            builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertEqual(len(self.runs(FIT)), 1)

    def test_restart_after_build_process_disappears(self):
        self.write_code('train.py', TRAINER.replace('sys.exit(8)', 'import time\n    time.sleep(45)'))
        self.commit('Wait after publication.')
        self.assertTrue(self.build('datasets/numbers')['ok'])
        program = """
import os, sys
from pathlib import Path
from tuldok_project import builds, launcher, plan
original = launcher.run
def launch(*args, **kwargs):
    def tick(seconds):
        if (Path(kwargs['directory']) / 'output/checkpoints-v1/step-4').is_dir():
            os._exit(72)
    return original(*args, on_tick=tick, **kwargs)
launcher.run = launch
with builds.opened(sys.argv[1]) as project:
    made = plan.review(project, [sys.argv[2]])
builds.execute(sys.argv[1], made, confirm=lambda _: True)
"""
        caller = subprocess.run([sys.executable, '-c', program, self.folder, FIT],
                                cwd=REPOSITORY, timeout=75, capture_output=True)
        self.assertEqual(caller.returncode, 72, caller.stderr)
        orphan, = self.runs(FIT)
        directory = Path(orphan['directory'])
        self.wait_until(lambda: (directory / launcher.OUTCOME_FILE).is_file())
        self.assertEqual(orphan['state'], 'unknown')
        detail = self.call(self.service(start=False), 'run', {'run': orphan['id']})
        self.assertEqual(detail['state'], 'unknown')
        self.assertIsNone(detail['exit_status'])
        self.assertIsNone(detail['seconds'])
        self.assertIsNone(detail['product'])
        self.assertIn('Unverified', detail['problem'])
        self.assertIn('cancelled', detail['problem'])
        shown = self.cli('run', self.folder, orphan['id'])
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('Unverified', shown.stdout)
        self.assertEqual(self.runs(FIT)[0]['problem'], orphan['problem'])
        recovered = checkpoints.inspect_checkpoint(directory / 'output', 4)
        result = self.cli('build', self.folder, FIT, '--continue-from', orphan['id'], '4',
                          recovered.identity, '--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.states()[FIT], 'built')

    def test_rebuilt_dataset_cannot_replace_the_original(self):
        self.interrupt()
        source = self.code / 'make_data.py'
        self.write_code('make_data.py', source.read_text() + '\n# new revision\n')
        self.commit('Update the data producer.')
        self.assertTrue(self.build('datasets/numbers')['ok'])
        with self.assertRaisesRegex(ProjectError, 'input runs'):
            self.review()

    def test_owner_exit_after_a_continued_command_requires_the_retained_copy(self):
        self.interrupt(TRAINER + """
if step == 2:
    checkpoints.publish(out, 6, lambda f: f.write(b'6'), compatibility='test', parent=item)
    sys.exit(9)
""")
        program = """
import os, sys, json
from tuldok_project import builds, launcher, plan
launch = launcher.run
def disappear(*args, **kwargs):
    launch(*args, **kwargs)
    os._exit(72)
launcher.run = disappear
with builds.opened(sys.argv[1]) as project:
    made = plan.review(project, **json.loads(sys.argv[2]))
builds.execute(sys.argv[1], made, confirm=lambda _: True)
"""
        caller = subprocess.run([sys.executable, '-c', program, self.folder, json.dumps(self.options)],
                                cwd=REPOSITORY, timeout=75, capture_output=True)
        self.assertEqual(caller.returncode, 72, caller.stderr)
        interrupted = self.runs(FIT)[0]
        self.assertEqual(interrupted['state'], 'unknown')
        shown = self.cli('run', self.folder, interrupted['id'])
        self.assertIn('--continue-at ' + interrupted['id'] + ' 6', shown.stdout)
        directory = Path(interrupted['directory'])
        item = checkpoints.inspect_checkpoint(directory / 'output', 6)
        self.options['continuation'] = dict(run=interrupted['id'], step=6, identity=item.identity)
        prior = directory / 'resume'
        saved = checkpoints.inspect_checkpoint(prior, 2)
        with mock.patch.object(checkpoints, 'open_checkpoint', side_effect=AssertionError('Read during planning')):
            made = self.review()
        self.assertTrue(any('retained staged checkpoint' in note for note in made['notes']))
        (prior / saved.path).write_bytes(b'X')
        rejected = builds.execute(self.folder, made, confirm=lambda _: True)['steps'][0]
        self.assertIn('digest', rejected['problem'])
        self.assertFalse(Path(rejected['directory'], 'output', 'weights.json').exists())
        (prior / saved.path).unlink()
        with self.assertRaisesRegex(ProjectError, 'no intact copy'):
            self.review()
        (prior / saved.path).write_bytes(self.payload.read_bytes())
        result = self.cli('build', self.folder, FIT, '--continue-from', interrupted['id'], '6', item.identity, '--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.states()[FIT], 'built')

    def test_no_retroactive_confirmation_or_unverified_historical_input(self):
        self.interrupt(TRAINER.replace('restored_step=step', 'restored_step=step+1') +
                       "checkpoints.publish(out, 6, lambda f: f.write(b'6'), compatibility='test', parent=item)\n")
        failed = builds.execute(self.folder, self.review(), confirm=lambda _: True)['steps'][0]
        directory = Path(failed['directory']) / 'output'
        (directory / 'continuation.json').write_text(json.dumps(dict(
            parent_run=self.selection['run'], parent_checkpoint=self.selection['identity'], restored_step=2)))
        item = checkpoints.inspect_checkpoint(directory, 6)
        self.options['continuation'] = dict(run=failed['run_id'], step=6, identity=item.identity)
        with self.assertRaisesRegex(ProjectError, 'continuation.json'):
            self.review()
        with self.opened() as project:
            project._execute('UPDATE {schema}.runs SET restoration = NULL WHERE id = %s', (failed['run_id'],))
        with self.assertRaisesRegex(ProjectError, 'earlier verified attempt'):
            self.review()

    def test_step_observation_reads_a_bounded_tail_and_ignores_an_unfinished_line(self):
        directory = self.temporary / 'training'
        directory.mkdir()
        path = directory / 'metrics.jsonl'
        row = b'{"step":12,"time":0.1}\n'
        path.write_bytes(row * 10000 + b'{"step":13')
        with mock.patch.object(os, 'pread', wraps=os.pread) as read:
            self.assertEqual(continuation._last_logged_step(self.temporary), 12)
        self.assertLessEqual(read.call_args.args[1], 2 * training.LINE_BYTES + 2)
        for tail in [b'{}\n', b'{"time":0,"step":true}\n', b'{"time":-1,"step":4}\n',
                     b'{"time":0,"step":9007199254740992}\n', row.rstrip() + b' ' * training.LINE_BYTES + b'\n']:
            path.write_bytes(row + tail)
            self.assertIsNone(continuation._last_logged_step(self.temporary))
        path.unlink()
        outside = self.temporary / 'private'
        outside.write_bytes(row)
        path.symlink_to(outside)
        self.assertIsNone(continuation._last_logged_step(self.temporary))
        path.unlink()
        os.mkfifo(path)
        self.assertIsNone(continuation._last_logged_step(self.temporary))

    def test_short_continuation_with_sparse_log_and_unknown_parent(self):
        self.interrupt(TRAINER + """
from tuldok_log import Logger
with Logger(out) as log:
    log.log(9, loss=1)
""")
        result = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertTrue(result['ok'], result)
        with self.opened() as project:
            report = builds.run_details(project, result['steps'][0]['run_id'])['restoration']
        self.assertEqual(report['first_after_checkpoint']['step'], 9)
        self.assertGreaterEqual(report['first_after_checkpoint']['seconds'], report['staging_seconds'])
        self.assertIsNone(report['first_after_parent'])
        self.assertIsNone(report['first_logged_after_parent'])
        self.assertEqual(report['first_logged_after_checkpoint']['step'], 9)
        shown = self.cli('run', self.folder, result['steps'][0]['run_id'])
        self.assertRegex(shown.stdout, r'first metric past checkpoint\s+step 9 at .* s on trainer log clock')
        self.assertIn('from staging (launcher sample)', shown.stdout)
        self.assertRegex(shown.stdout, r'first metric past parent\s+unknown')

    def test_timing_is_optional_and_cannot_change_the_verified_selection(self):
        self.interrupt(TRAINER.replace('restore_seconds=0.01', 'restore_seconds=True, construction_seconds=-1'))
        directory = self.source / 'training'
        directory.mkdir()
        (directory / 'metrics.jsonl').write_bytes(b'{"time":1,"step":1}\n')
        result = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertTrue(result['ok'])
        with self.opened() as project:
            report = builds.run_details(project, result['steps'][0]['run_id'])['restoration']
        self.assertEqual(report['last_logged_step'], 1)
        self.assertIsNone(report['logged_step_gap'])
        self.assertIsNone(report['restore_seconds'])
        self.assertIsNone(report['construction_seconds'])
        self.assertIsNone(report['first_after_parent'])

    def test_cannot_change_selection_or_mix_modes(self):
        self.interrupt()
        with self.opened() as project:
            for options in (dict(working_files=True), dict(extra_env={'MORE': '1'}), dict(targets=[FIT, 'recipes/fit-b']),
                            dict(continuation=dict(self.selection, identity='a' * 64)),
                            dict(continuation=dict(self.selection, step=True)), dict(continuation={})):
                with self.subTest(options=options), self.assertRaises(ProjectError):
                    plan.review(project, **{**self.options, **options})
            made = plan.review(project, **self.options)
            with self.assertRaises(ProjectError):
                plan.review(project, [FIT], expected=made['review'])
        made.pop('continuation')
        with self.assertRaises(ProjectError):
            builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertEqual(len(self.runs(FIT)), 1)

    def test_changed_sources_and_stale_approval(self):
        self.interrupt()
        served = self.service(start=False)
        asked = served.call('request_build', self.options, AGENT, contract_version=2)
        self.write_code('train.py', TRAINER + '\n# changed\n')
        self.commit('Changed the trainer.')
        with self.assertRaises(ProjectError):
            self.review()
        self.assertEqual(self.refused(served, 'approve_build', {'request': asked['id']}).code, 'stale')
        self.assertEqual(len(self.runs(FIT)), 1)

    def test_parent_commit_survives_another_build_and_edits_after_review(self):
        self.interrupt()
        parent = self.runs(FIT)[0]['commit']
        self.write_code('train.py', """from pathlib import Path
import sys
Path(sys.argv[sys.argv.index('--out') + 1], 'weights.json').write_text('new')
""")
        self.commit('Start another experiment.')
        self.assertTrue(self.build(FIT)['ok'])
        [current] = self.products(FIT)
        self.selection['parent_commit'] = parent
        served = self.service()
        reviewed = served.call('plan', self.options, AGENT, contract_version=3)
        asked = served.call('request_build', dict(self.options, review=reviewed['review']), AGENT, contract_version=3)
        self.assertEqual(asked['covers']['commit'], parent)
        self.write_code('train.py', 'raise Exception("staged")')
        self.commit('Keep working after review.')
        self.write_code('train.py', 'draft')
        self.git('add', 'code/train.py')
        self.write_code('train.py', 'another draft')
        self.call(served, 'approve_build', {'request': asked['id']})
        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'succeeded', done)
        child = self.call(served, 'run', {'run': self.runs(FIT)[0]['id']})
        self.assertEqual(child['continuation'], self.selection)
        self.assertEqual(child['commit'], parent)
        self.assertFalse(child['product']['current'])
        self.assertIn('in run history', self.cli('run', self.folder, child['id']).stdout)
        self.assertEqual(Path(child['directory'], 'output', 'weights.json').read_text(), '2')
        self.assertEqual(self.products(FIT), [current])
        self.assertEqual((self.code / 'train.py').read_text(), 'another draft')
        self.assertEqual(subprocess.check_output(['git', 'show', ':code/train.py'], cwd=self.root), b'draft')

    def test_parent_commit_is_exact_and_bound_to_the_attempt_and_review(self):
        self.interrupt()
        parent = self.runs(FIT)[0]['commit']
        normal = self.review()
        self.git('commit', '--allow-empty', '-qm', 'Another compatible revision.')
        newer = self.review().review['commit']
        for value in (None, 1, parent[:12], parent + '\n', 'HEAD', newer):
            self.selection['parent_commit'] = value
            with self.subTest(commit=value), self.assertRaises(ProjectError):
                self.review()
        self.selection['parent_commit'] = parent
        pinned = self.review()
        self.assertNotEqual(pinned['review'], normal['review'])
        pinned.review['commit'] = newer
        with self.assertRaises(ProjectError):
            builds.execute(self.folder, pinned, confirm=lambda _: True)
        self.assertEqual(len(self.runs(FIT)), 1)

    def test_parent_commit_rechecks_input_runs(self):
        self.interrupt()
        self.selection['parent_commit'] = self.runs(FIT)[0]['commit']
        pinned = self.review()
        source = self.code / 'make_data.py'
        self.write_code('make_data.py', source.read_text() + '\n# new revision\n')
        self.commit('Update the data producer.')
        self.assertTrue(self.build('datasets/numbers')['ok'])
        with self.assertRaises(ProjectError):
            self.review()
        with self.assertRaises(ProjectError):
            builds.execute(self.folder, pinned, confirm=lambda _: True)
        self.assertEqual(len(self.runs(FIT)), 1)

    def test_parent_commit_can_repeat_without_replacing_a_compatible_product(self):
        self.interrupt()
        self.assertTrue(builds.execute(self.folder, self.review(), confirm=lambda _: True)['ok'])
        [current] = self.products(FIT)
        self.selection['parent_commit'] = current['commit']
        done = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertTrue(done['ok'], done)
        self.assertEqual(len(done['steps']), 1)
        self.assertEqual(self.products(FIT), [current])

    def test_parent_commit_uses_no_working_tree_comparison(self):
        self.assertTrue(self.build('datasets/numbers')['ok'])
        self.interrupt()
        self.selection['parent_commit'] = self.runs(FIT)[0]['commit']
        self.write_code('make_data.py', 'raise Exception("new producer")')
        self.write_code('train.py', 'raise Exception("new trainer")')
        self.commit('Change both commands.')
        with (mock.patch.object(builds.snapshot, '_changed_tracked', side_effect=AssertionError('Git status')),
              mock.patch.object(builds.snapshot, 'located', side_effect=AssertionError('HEAD'))):
            done = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertTrue(done['ok'], done)
        self.assertEqual(len(self.runs('datasets/numbers')), 1)

    def test_parent_commit_missing_after_review_refuses_cached_code(self):
        self.interrupt()
        parent = self.selection['parent_commit'] = self.runs(FIT)[0]['commit']
        pinned = self.review()
        self.git('commit', '--allow-empty', '-qm', 'Move HEAD.')
        obj = self.root / '.git' / 'objects' / parent[:2] / parent[2:]
        hidden = obj.rename(self.temporary / 'unavailable-commit')
        try:
            with self.assertRaisesRegex(ProjectError, 'no longer has commit'):
                builds.execute(self.folder, pinned, confirm=lambda _: True)
        finally:
            hidden.rename(obj)
        self.assertEqual(len(self.runs(FIT)), 1)

    def test_parent_commit_recreates_evicted_code_for_a_python_request(self):
        self.interrupt()
        self.selection['parent_commit'] = self.runs(FIT)[0]['commit']
        self.write_code('train.py', 'raise Exception("a later project")')
        self.commit('Move HEAD.')
        cache = self.home / self.project_id / 'code'
        cache.rename(cache.with_name('evicted'))
        with v1.Project(self.folder, request=True) as client:
            made = client.plan(FIT, continuation=self.selection)
            asked = client.submit(made, key='f' * 32)
            self.assertEqual(client.status(asked['id'], preview=True)['preview']['continuation'], self.selection)
            made['continuation'].pop('parent_commit')
            with self.assertRaises(ProjectError):
                client.submit(made, key='a' * 32)
        self.call(self.service(), 'approve_build', {'request': asked['id']})
        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'succeeded', done)
        self.assertEqual(self.products(FIT)[0]['commit'], self.selection['parent_commit'])

    def test_parent_commit_rejects_archive_damage_during_training(self):
        self.interrupt(TRAINER + """
Path(__file__).chmod(0o644)
Path(__file__).write_text('changed')
""")
        self.selection['parent_commit'] = self.runs(FIT)[0]['commit']
        done = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertFalse(done['ok'], done)
        self.assertIn('cached code changed', done['steps'][0]['problem'])
        self.assertEqual(self.products(FIT), [])

    def cli(self, *args):
        return subprocess.run([sys.executable, '-m', 'tuldok_project', *map(str, args)], cwd=REPOSITORY,
                              capture_output=True, text=True, timeout=90)

    def test_receipt_help_points_interrupted_trainers_to_review(self):
        result = self.cli('resume', '--help')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('tu run FOLDER RUN', result.stdout)
        self.assertIn('tu plan FOLDER --continue-at RUN STEP', result.stdout)

    def test_cli_saved_review_round_trip(self):
        self.interrupt()
        review = self.temporary / 'selection.json'
        result = self.cli('plan', self.folder, FIT, '--continue-from', *self.selection.values(), '--save-review', review)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.selection['identity'], result.stdout)
        saved = json.loads(review.read_text())
        self.assertEqual(saved['continuation'], self.selection)
        result = self.cli('build', self.folder, '--review', review, '--yes')
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        result = self.cli('run', self.folder, self.runs(FIT)[0]['id'], '--json')
        self.assertEqual(json.loads(result.stdout)['continuation'], self.selection)

    def test_plan_by_step_saves_the_same_identity_and_can_choose_an_earlier_save(self):
        self.interrupt()
        run = self.selection['run']
        before = self.runs(FIT)
        shown = self.cli('run', self.folder, run[:10])
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('2, 4', shown.stdout)
        hint, = [line for line in shown.stdout.splitlines() if line.startswith('tu plan ')]
        command = shlex.split(hint)
        self.assertEqual(command, ['tu', 'plan', str(self.folder), '--continue-at', run, '4'])
        preview = self.cli(*command[1:], '--json')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(json.loads(preview.stdout)['continuation']['step'], 4)
        exact = self.temporary / 'exact.json'
        short = self.temporary / 'short.json'
        result = self.cli('plan', self.folder, FIT, '--continue-from', *self.selection.values(), '--save-review', exact)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.cli('plan', self.folder, '--continue-at', run[:10], 2, '--save-review', short)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.selection['identity'], result.stdout)
        self.assertEqual(json.loads(short.read_bytes()), json.loads(exact.read_bytes()))
        self.assertEqual(self.runs(FIT), before)
        result = self.cli('build', self.folder, '--review', short, '--yes')
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        child = self.runs(FIT)[0]
        self.assertEqual(Path(child['directory'], 'output', 'weights.json').read_text(), '2')

    def test_requested_run_audit_is_inspect_only_and_releases_both_locks(self):
        self.interrupt(step=4)
        self.payload.write_bytes(b'X')
        service = self.service(start=False)
        run = self.selection['run']
        args = dict(run=run, verify_checkpoints=True)
        reader = dict(AGENT, scopes=['inspect'])
        before = self.runs(FIT)
        with mock.patch.object(checkpoints, 'verify_recent', side_effect=AssertionError):
            old = service.call('run', dict(run=run), reader)
            self.assertNotIn('checkpoint_check', old)
            with self.assertRaises(ProjectError) as caught:
                service.call('run', args, reader)
            self.assertEqual(caught.exception.code, 'invalid')
            with self.assertRaises(ProjectError) as caught:
                service.call('run', args, dict(reader, scopes=[]), contract_version=2)
            self.assertEqual(caught.exception.code, 'forbidden')
            for request in (dict(run=run), dict(run=run, verify_checkpoints=False)):
                self.assertEqual(service.call('run', request, reader, contract_version=2),
                                 dict(old, checkpoint_check=None))
            with self.assertRaises(ProjectError) as caught:
                service.call('run', dict(args, verify_checkpoints=1), reader, contract_version=2)
            self.assertEqual(caught.exception.code, 'invalid')

        audit = checkpoints.verify_recent

        def check(output, run_id):
            self.assertFalse(service._lock.locked())
            with self.opened():
                pass
            return audit(output, run_id)

        with mock.patch.object(checkpoints, 'verify_recent', side_effect=check) as invoked:
            result = service.call('run', args, reader, contract_version=2)
            invoked.assert_called_once()
        self.assertNotIn('env', result)
        verified = result['checkpoint_check']
        self.assertEqual(verified, v1.verify_checkpoints(self.folder, run))
        self.assertEqual(verified['status'], 'incomplete')
        latest, older = verified['checkpoints']
        self.assertEqual(latest, dict(step=4, status='invalid'))
        self.assertEqual(older['identity'], checkpoints.inspect_checkpoint(self.source, 2).identity)
        self.assertEqual(self.runs(FIT), before)
        (self.source/'checkpoints-v1'/'unrecognized').mkdir()
        with self.assertRaises(ProjectError) as caught:
            service.call('run', args, reader, contract_version=2)
        self.assertEqual(caught.exception.code, 'stale')

    def test_latest_checked_review_hashes_only_the_highest_step_and_pins_it(self):
        self.interrupt(step=4)
        run = self.selection['run']
        before = self.runs(FIT)
        read = checkpoints._audit_state
        seen = []

        def check(root, item):
            with self.opened():
                seen.append(item.step)
            return read(root, item)

        with mock.patch.object(checkpoints, '_audit_state', side_effect=check):
            candidate = v1.latest_checkpoint(self.folder, run[:10])
        self.assertEqual(seen, [4])
        self.assertEqual(candidate, dict(target=FIT, continuation=self.selection))
        self.assertIn('latest_checkpoint', v1.capabilities())
        with v1.Project(self.folder) as client:
            made = client.plan(candidate['target'], continuation=candidate['continuation'])
        review = self.temporary / 'checked.json'
        result = self.cli('plan', self.folder, '--check-latest', run[:10], '--save-review', review, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['continuation'], self.selection)
        saved = json.loads(review.read_bytes())
        self.assertEqual(saved['review'], made['review'])
        self.assertEqual(saved['continuation'], self.selection)
        self.assertEqual(self.runs(FIT), before)
        with mock.patch.dict(os.environ, TULDOK_RUN_ID=run):
            checkpoints.publish(self.source, 6, lambda f: f.write(b'six'), compatibility='test')
        result = self.cli('build', self.folder, '--review', review, '--yes')
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        child = self.runs(FIT)[0]
        with self.opened() as project:
            detail = builds.run_details(project, child['id'])
        self.assertEqual(detail['continuation'], self.selection)
        self.assertEqual(detail['restoration']['status'], 'confirmed')
        self.assertEqual(Path(child['directory'], 'output', 'weights.json').read_text(), '4')

    def test_latest_check_never_falls_back_to_the_intact_older_step(self):
        self.interrupt(step=4)
        run = self.selection['run']
        before = self.runs(FIT)
        review = self.temporary / 'latest.json'
        self.payload.write_bytes(b'X')
        with self.assertRaisesRegex(ProjectError, 'step 4.*changed'):
            v1.latest_checkpoint(self.folder, run)
        result = self.cli('plan', self.folder, '--check-latest', run, '--save-review', review)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--verify-checkpoints', result.stderr)
        self.assertFalse(review.exists())
        self.assertEqual(self.runs(FIT), before)
        self.assertEqual(v1.verify_checkpoints(self.folder, run)['checkpoints'][1]['status'], 'verified')

    def test_latest_check_refuses_conflicting_choices_and_rechecks_at_staging(self):
        self.interrupt(step=4)
        run = self.selection['run']
        parent = self.runs(FIT)[0]['commit']
        review = self.temporary / 'checked.json'
        for flags in [(FIT,), ('--all',), ('--eligible',), ('--scratch',), ('--recover',),
                      ('--impact',), ('--continue-at', run, 2), ('--continue-from', *self.selection.values())]:
            with self.subTest(flags=flags):
                result = self.cli('plan', self.folder, *flags, '--check-latest', run)
                self.assertNotEqual(result.returncode, 0)
        self.assertNotEqual(self.cli('build', self.folder, '--check-latest', run, '--yes').returncode, 0)
        result = self.cli('plan', self.folder, '--check-latest', run, '--parent-commit', parent, '--save-review', review)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(review.read_bytes())['continuation'], dict(self.selection, parent_commit=parent))
        self.payload.write_bytes(b'X')
        self.assertNotEqual(self.cli('build', self.folder, '--review', review, '--yes').returncode, 0)
        self.assertIn('digest', self.runs(FIT)[0]['problem'])
        self.assertFalse(self.products(FIT))

    def test_plan_by_step_never_substitutes_a_different_save_or_starts_a_build(self):
        self.interrupt()
        run = self.selection['run']
        review = self.temporary / 'plan.json'
        for token, step in [(run, 3), (run, -1), (run, 'latest'), (run, 2 ** 63), (run[:3], 2)]:
            result = self.cli('plan', self.folder, '--continue-at', token, step, '--save-review', review)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(review.exists())
        for other in [(FIT,), ('--all',), ('--eligible',), ('--recover',), ('--scratch',),
                      ('--continue-from', *self.selection.values())]:
            result = self.cli('plan', self.folder, *other, '--continue-at', run, 2)
            self.assertNotEqual(result.returncode, 0, other)
        self.assertNotEqual(self.cli('build', self.folder, '--continue-at', run, 2, '--yes').returncode, 0)
        self.assertEqual(len(self.runs(FIT)), 1)
        parent = self.runs(FIT)[0]['commit']
        result = self.cli('plan', self.folder, '--continue-at', run, 2, '--parent-commit', parent, '--save-review', review)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(review.read_bytes())['continuation'], dict(self.selection, parent_commit=parent))
        self.payload.write_bytes(b'X')
        result = self.cli('build', self.folder, '--review', review, '--yes')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('digest', self.runs(FIT)[0]['problem'])
        self.assertFalse(self.products(FIT))

    def test_parent_commit_saved_review_from_dirty_checkout(self):
        self.interrupt()
        parent = self.runs(FIT)[0]['commit']
        self.write_code('train.py', 'raise Exception("draft")')
        review = self.temporary / 'selection.json'
        result = self.cli('plan', self.folder, FIT, '--continue-from', *self.selection.values(),
                          '--parent-commit', parent, '--save-review', review)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(parent, result.stdout)
        self.assertEqual(json.loads(review.read_text())['continuation']['parent_commit'], parent)
        self.commit('Move on to a different trainer.')
        result = self.cli('build', self.folder, '--review', review, '--yes')
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.products(FIT)[0]['commit'], parent)
        self.assertEqual(self.states()[FIT], 'out-of-date')
        self.assertNotEqual(self.cli('plan', self.folder, FIT, '--parent-commit', parent).returncode, 0)
        self.assertNotEqual(self.cli('build', self.folder, '--parent-commit', parent, '--review', review,
                                     '--yes').returncode, 0)

    def configure_pytorch(self):
        def configure(document):
            run = document['run']
            run['command'] = ['python', 'train.py', '--output', '{output}']
            run['outputs']['weights']['path'] = 'checkpoints-v1/step-24/state'

        self.edit(FIT, configure)

    @unittest.skipUnless(importlib.util.find_spec('torch'), 'Run with CPU PyTorch.')
    def test_linux_cpu_allocation_failure_recovers_in_flight_gradients(self):
        # Restrict only this trainer for a single allocation. Never touch the requested pages.
        self.check_resource_failure('memory', 10, 'DefaultCPUAllocator', 'host memory', """
import resource
from tuldok_log import Logger
log_step = Logger.log
def allocate(self, step, **values):
    log_step(self, step, **values)
    if step == 10:
        old = resource.getrlimit(resource.RLIMIT_AS)
        virtual = int(Path('/proc/self/statm').read_text().split()[0]) * os.sysconf('SC_PAGE_SIZE')
        limit = virtual + (8 << 20)
        if old[0] != resource.RLIM_INFINITY:
            limit = min(limit, old[0])
        resource.setrlimit(resource.RLIMIT_AS, (limit, old[1]))
        try:
            torch.empty(64 << 20, dtype=torch.uint8, device='cpu')
        finally:
            resource.setrlimit(resource.RLIMIT_AS, old)
        raise AssertionError('The CPU allocation unexpectedly succeeded')
Logger.log = allocate
""")

    @unittest.skipUnless(os.environ.get('TULDOK_TEST_PRIVATE_TMPFS') == '1', 'Requires a private 8 MiB test volume.')
    def test_private_volume_full_during_save_and_restaging(self):
        self.assertTrue(os.path.ismount(self.temporary.parent))
        self.assertEqual(shutil.disk_usage(self.temporary).total, 8 << 20)
        self.check_resource_failure('disk', 16, '[Errno 28]', 'storage space', """
save_state = torch.save
def oversized(state, stream):
    if state['step'] == 16:
        state['extra'] = torch.zeros(9 << 20, dtype=torch.uint8, device='cpu')
    save_state(state, stream)
torch.save = oversized
""")

    @unittest.skipUnless(os.environ.get('TULDOK_TEST_PRIVATE_TMPFS') == '1', 'Requires a private 8 MiB test volume.')
    def test_private_volume_full_through_outcome_publication(self):
        self.assertTrue(os.path.ismount(self.temporary.parent))
        self.assertEqual(shutil.disk_usage(self.temporary).total, 8 << 20)
        self.check_resource_failure('outcome', 10, None, 'storage space', f"""
import shutil
from tuldok_log import Logger
log_step = Logger.log
def fill(self, step, **values):
    log_step(self, step, **values)
    if step == 10:
        with Path({str(self.temporary / 'reserve')!r}).open('xb') as handle:
            space = shutil.disk_usage(handle.name)
            if space.total != 8 << 20:
                raise AssertionError('Not on the private volume.')
            os.posix_fallocate(handle.fileno(), 0, space.free)
        os._exit(7)
Logger.log = fill
""")

    def check_resource_failure(self, mode, interrupted, evidence, hint, fault):
        import test_tuldok_checkpoint_training as training
        import textwrap

        if not metadata.version('torch').endswith('+cpu'):
            self.skipTest('Use the CPU-only PyTorch interpreter.')
        self.configure_pytorch()
        wrapper = f"""
import os, sys, torch
from pathlib import Path
sys.path.insert(0, {str(REPOSITORY)!r})
if os.environ.get('TULDOK_RUN_ID') and '--resume-from' not in sys.argv:
{textwrap.indent(fault, '    ')}
"""
        state = 'unknown' if mode == 'outcome' else 'failed'
        self.interrupt(wrapper + training.TRAIN.read_text(), step=8, expected_state=state)
        if mode == 'outcome':
            self.assertEqual(shutil.disk_usage(self.temporary).free, 0)
            (self.temporary / 'reserve').unlink()
            self.assertFalse((self.source.parent / launcher.OUTCOME_FILE).exists())
        before = self.payload.read_bytes()
        self.assertEqual(self.products(FIT), [])
        self.assertEqual([x.name for x in (self.source / 'checkpoints-v1').iterdir()], ['step-8'])
        parent = json.loads(self.cli('run', self.folder, self.selection['run'], '--json').stdout)
        self.assertEqual(parent['state'], state)
        stderr = (self.source.parent / 'stderr.log').read_text()
        if evidence:
            self.assertIn(evidence, stderr)
        else:
            self.assertEqual(parent['strays'], 0)
            self.assertIsNone(parent['exit_status'])
            self.assertNotIn('could not be stopped', parent['problem'])
        self.assertIn(hint, parent['problem'], stderr)
        self.assertNotIn('CUDA', parent['problem'])
        self.assertEqual(parent['recovery']['count'], 1)
        if mode == 'disk':
            self.check_full_staging()
        result = self.cli('build', self.folder, FIT, '--continue-from', *self.selection.values(), '--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        child = self.runs(FIT)[0]
        self.assertEqual(child['state'], 'succeeded')
        output = Path(child['directory']) / 'output'
        self.compare_control(self.source, output, interrupted_at=interrupted)
        self.assertEqual(self.payload.read_bytes(), before)
        self.assertEqual(checkpoints.inspect_checkpoint(output, 16).parent, self.selection['identity'])
        record = json.loads(self.cli('run', self.folder, child['id'], '--json').stdout)
        report = record['restoration']
        self.assertEqual(report['status'], 'confirmed')
        self.assertEqual((report['last_logged_step'], report['logged_step_gap']), (interrupted, interrupted - 8))
        for field in ('restore_seconds', 'staging_seconds', 'verification_seconds'):
            self.assertGreater(report[field], 0)
        self.assertEqual(len(self.runs(FIT)), 3 if mode == 'disk' else 2)
        print(json.dumps(dict(failure=mode, restoration=report, seconds=record['seconds'])), flush=True)

    def check_full_staging(self):
        def reserve(event, item):
            if event == 'start':
                space = shutil.disk_usage(item['directory'])
                self.assertEqual(space.total, 8 << 20)
                os.posix_fallocate(filler.fileno(), 0, space.free - 4096)

        with (self.temporary / 'reserve').open('xb') as filler:
            try:
                failed, = builds.execute(self.folder, self.review(), confirm=lambda _: True, on_event=reserve)['steps']
            finally:
                filler.truncate(0)
        self.assertEqual(failed['state'], 'failed')
        self.assertIn('[Errno 28]', failed['problem'])
        self.assertIn('stage the checkpoint', failed['problem'])
        self.assertIn('No trainer started', failed['problem'])
        self.assertIn(f'{self.payload.stat().st_size}-byte payload', failed['problem'])
        self.assertFalse(Path(failed['directory'], 'resume').exists())
        self.assertFalse(Path(failed['directory'], 'stdout.log').exists())
        record = json.loads(self.cli('run', self.folder, failed['run_id'], '--json').stdout)
        self.assertEqual(record['restoration']['status'], 'not-staged')
        self.assertEqual(self.products(FIT), [])

    @unittest.skipUnless(importlib.util.find_spec('torch'), 'Run with CPU PyTorch.')
    def test_close_application_mid_save(self):
        self.check_service_exit(abrupt=False)

    @unittest.skipUnless(importlib.util.find_spec('torch'), 'Run with CPU PyTorch.')
    def test_service_killed_mid_save_recovers_before_parent_collects_exit(self):
        self.check_service_exit(abrupt=True)

    def check_service_exit(self, *, abrupt):
        import test_tuldok_checkpoint_training as training

        self.configure_pytorch()
        writing = self.hold / 'writing'
        wrapper = f"""
import os, sys, time, torch
from pathlib import Path
sys.path.insert(0, {str(REPOSITORY)!r})
if os.environ.get('TULDOK_RUN_ID') and '--resume-from' not in sys.argv:
    save = torch.save
    def pause(state, stream):
        if state['step'] == 16:
            stream.write(b'partial')
            stream.flush()
            Path({str(writing)!r}).touch()
            time.sleep(60)
        save(state, stream)
    torch.save = pause
"""
        self.write_code('train.py', wrapper + training.TRAIN.read_text())
        self.commit('Pause during the second checkpoint.')
        request = self.call(self.service(start=False), 'request_build', {'targets': [FIT]})
        program = """
import sys
from tuldok_project.service import Service
service = Service(sys.argv[1])
service.start()
sys.stdin.read(1)
service.close()
"""
        with subprocess.Popen([sys.executable, '-c', program, self.folder], cwd=REPOSITORY,
                              stdin=subprocess.PIPE) as worker:
            try:
                self.wait_until(writing.exists)
                run, = self.runs(FIT)
                self.assertEqual((run['state'], run['owner_pid']), ('running', worker.pid))
                if abrupt:
                    worker.kill()
                    # Observe exit without reaping. The PID still exists when the new worker opens the project.
                    self.wait_until(lambda: os.waitid(os.P_PID, worker.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG))
                else:
                    worker.stdin.close()
                    self.assertEqual(worker.wait(timeout=30), 0)
                self.service()
                done = self.wait_for(request['id'], seconds=10)
                self.assertEqual(done['state'], 'failed' if abrupt else 'cancelled')
                self.assertEqual(done['recovery']['run'], run['id'])
                self.assertEqual(self.runs(FIT)[0]['state'], 'unknown' if abrupt else 'cancelled')
            finally:
                if worker.poll() is None:
                    worker.kill()
                worker.wait(timeout=10)
        directory = Path(run['directory'])
        self.wait_until(lambda: (directory / launcher.OUTCOME_FILE).is_file())
        self.assertEqual(launcher.strays(run['id']), [])
        self.assertEqual(self.products(FIT), [])
        source = directory / 'output'
        self.assertTrue(list((source / 'checkpoints-v1').glob('.writing-*')))
        self.assertEqual(v1.verify_checkpoints(self.folder, run['id'])['unpublished_writes'], 1)
        listing = self.cli('run', self.folder, run['id'], '--json')
        self.assertEqual(listing.returncode, 0, listing.stderr)
        recovery = json.loads(listing.stdout)['recovery']
        self.assertEqual((recovery['status'], recovery['count']), ('listed', 1))
        item, = recovery['checkpoints']
        self.assertEqual(item['step'], 8)
        result = self.cli('build', self.folder, FIT, '--continue-from', run['id'], item['step'], item['identity'], '--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        child, parent = self.runs(FIT)
        self.assertEqual(parent['id'], run['id'])
        output = Path(child['directory']) / 'output'
        self.assertEqual(checkpoints.inspect_checkpoint(output, 16).parent, item['identity'])
        report = json.loads(self.cli('run', self.folder, child['id'], '--json').stdout)['restoration']
        self.assertEqual((report['status'], report['last_logged_step'], report['logged_step_gap']),
                         ('confirmed', 16, 8))
        self.assertGreater(report['restore_seconds'], 0)
        self.compare_control(source, output, interrupted_at=16)

    def compare_control(self, source, child, *, interrupted_at, trainer=None):
        import test_tuldok_checkpoint_training as training

        control = self.temporary / 'uninterrupted'
        env = dict(os.environ, CUDA_VISIBLE_DEVICES='')
        env.pop('TULDOK_RUN_ID', None)
        subprocess.run([sys.executable, trainer or self.code / 'train.py', '--output', control],
                       env=env, check=True, timeout=90, capture_output=True)
        self.assertEqual(training.trace(source), training.trace(control)[:interrupted_at])
        self.assertEqual(training.trace(child), training.trace(control)[8:])
        training.Continuation.compare_states(self, control, child)

    @unittest.skipUnless(importlib.util.find_spec('torch'), 'Run with CPU PyTorch.')
    def test_pytorch_managed_continuation_matches_uninterrupted_training(self):
        self.check_pytorch_continuation(original=False)

    @unittest.skipUnless(importlib.util.find_spec('torch'), 'Run with CPU PyTorch.')
    def test_pytorch_parent_commit_matches_uninterrupted_training(self):
        self.check_pytorch_continuation(original=True)

    def check_pytorch_continuation(self, *, original):
        import test_tuldok_checkpoint_training as training

        self.configure_pytorch()
        wrapper = f"""
import os, sys
sys.path.insert(0, {str(REPOSITORY)!r})
from tuldok_log import Logger
if os.environ.get('TULDOK_RUN_ID') and '--resume-from' not in sys.argv:
    original = Logger.log
    def interrupt(self, step, **values):
        original(self, step, **values)
        if step == 10:
            raise RuntimeError('injected interruption after checkpoint 8')
    Logger.log = interrupt
"""
        self.interrupt(wrapper + training.TRAIN.read_text(), step=8)
        control = self.temporary / 'train.py'
        control.write_text((self.code / 'train.py').read_text())
        if original:
            self.selection['parent_commit'] = self.runs(FIT)[0]['commit']
            self.write_code('train.py', 'raise Exception("different optimizer")')
            self.commit('Start another experiment.')
        else:
            self.git('commit', '--allow-empty', '-qm', 'Unrelated commit.')
        done = builds.execute(self.folder, self.review(), confirm=lambda _: True)
        self.assertTrue(done['ok'], done)
        child = Path(done['steps'][0]['directory']) / 'output'
        self.compare_control(self.source, child, interrupted_at=10, trainer=control)
        self.assertEqual(checkpoints.inspect_checkpoint(child, 16).parent, self.selection['identity'])
        child_id = done['steps'][0]['run_id']
        detail = json.loads(self.cli('run', self.folder, child_id, '--json').stdout)
        report = detail['restoration']
        self.assertEqual((report['last_logged_step'], report['logged_step_gap']), (10, 2))
        self.assertEqual(report['checkpoint_bytes'], self.payload.stat().st_size)
        for name in ['staging_seconds', 'restore_seconds', 'verification_seconds']:
            self.assertGreater(report[name], 0)
        self.assertEqual(report['restore_seconds'], json.loads((child / 'continuation.json').read_bytes())['restore_seconds'])
        self.assertNotIn('construction_seconds', report)
        text = self.cli('run', self.folder, child_id).stdout
        self.assertIn('logged step gap', text)
        self.assertIn('trainer-reported restore', text)
        first, beyond = report['first_after_checkpoint'], report['first_after_parent']
        self.assertGreater(first['step'], 8)
        self.assertGreater(beyond['step'], 10)
        self.assertLessEqual(first['seconds'], beyond['seconds'])
        self.assertIn('first log seen past checkpoint', text)
        self.assertIn('first log seen past parent', text)
