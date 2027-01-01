"""Optional payload verification must neither select nor stage a replacement checkpoint."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from tuldok_log import checkpoints as cp
from tuldok_project import checkpoint_selections, continuation
from tuldok_project.errors import ProjectError


class PayloadAudit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.run_id = 'a'*32

    def save(self, step, data=b'checkpoint', run=None):
        with patch.dict(os.environ, TULDOK_RUN_ID=run or self.run_id):
            return cp.publish(self.out, step, lambda f: f.write(data), compatibility='private-key')

    def test_selected_manifest_tracks_a_prior_save_even_if_retired(self):
        with patch.dict(os.environ, TULDOK_RUN_ID=self.run_id):
            writer = cp.CheckpointWriter(self.out, compatibility='private-key', keep_last=1)
            first = writer.save(1, lambda f: f.write(b'a'))
            second = writer.save(2, lambda f: f.write(b'b'))
        self.assertFalse((self.out / first.path).exists())
        choice = dict(output=self.out, run=self.run_id, step=2, identity=second.identity)
        verified, foreign, different = checkpoint_selections.verify_selections(
            [choice, dict(choice, run='b'*32), dict(choice, identity=first.identity)])['checks']
        self.assertEqual(verified, dict(status='verified', bytes=1, manifest_parent=first.identity))
        self.assertEqual(foreign, dict(status='wrong-run'))
        self.assertEqual(different, dict(status='wrong-identity'))

        # A new internally consistent manifest with a different link is still the wrong selection.
        folder = (self.out / second.path).parent
        receipt = folder / (second.identity + '.json')
        changed = receipt.read_bytes().replace(first.identity.encode(), b'0'*64)
        receipt.unlink()
        (folder / (hashlib.sha256(changed).hexdigest() + '.json')).write_bytes(changed)
        self.assertEqual(checkpoint_selections.verify_selections([choice])['checks'], [different])

    def test_later_selection_cannot_hide_an_earlier_replacement(self):
        saves = [self.save(1), self.save(2)]
        choices = [dict(output=self.out, run=self.run_id, step=s.step, identity=s.identity) for s in saves]
        audit = cp._audit_state

        def replace(root, item):
            audit(root, item)
            if item.step == 2:
                payload = self.out / saves[0].path
                new = self.out / 'new'
                new.write_bytes(payload.read_bytes())
                new.replace(payload)

        with patch.object(cp, '_audit_state', replace):
            prior, last = checkpoint_selections.verify_selections(choices)['checks']
        self.assertEqual(prior, dict(status='invalid'))
        self.assertEqual(last['status'], 'verified')

    def audit(self):
        result = cp.verify_recent(self.out, self.run_id)
        self.assertNotIn('private-key', json.dumps(result))
        return result

    def selections(self, sizes):
        return [dict(output=self.out, run=self.run_id, step=step, identity=self.save(step, b'x'*size).identity)
                for step, size in enumerate(sizes, 1)]

    @patch.object(cp, '_PARALLEL_BYTES', 4)
    @patch.object(os, 'sched_getaffinity', return_value={0, 1})
    def test_selected_readers_overlap_and_recheck_after_both_finish(self, affinity):
        choices = self.selections([5, 6, 7])
        both = threading.Barrier(2, timeout=4)
        first_done = threading.Event()
        audit = cp._audit_state
        calls = []

        def read(root, item):
            calls.append(item.step)
            both.wait()
            stamp = audit(root, item)
            if item.step == 1:
                first_done.set()
            else:
                self.assertTrue(first_done.wait(4))
                first = self.out / 'checkpoints-v1/step-1/state'
                copy = self.out / 'other'
                copy.write_bytes(first.read_bytes())
                copy.replace(first)
            return stamp

        with patch.object(cp, '_AUDIT_BYTES', 11), patch.object(cp, '_audit_state', read):
            rows = checkpoint_selections.verify_selections(choices)['checks']
        self.assertCountEqual(calls, [1, 2])
        self.assertEqual(rows, [dict(status='invalid'), dict(status='verified', bytes=6, manifest_parent=None),
                                dict(status='over-budget')])

    @patch.object(cp, '_PARALLEL_BYTES', 4)
    @patch.object(os, 'sched_getaffinity', return_value={0, 1})
    def test_queued_selection_rechecks_the_path_before_hashing(self, affinity):
        choices = self.selections([4, 5])
        inspect = cp._inspect

        def change(root, step):
            if step == 2:
                first = self.out / 'checkpoints-v1/step-1/state'
                copy = self.out / 'replacement'
                copy.write_bytes(first.read_bytes())
                copy.replace(first)
            return inspect(root, step)

        with patch.object(cp, '_inspect', change), patch.object(cp, '_audit_state', wraps=cp._audit_state) as read:
            rows = checkpoint_selections.verify_selections(choices)['checks']
        self.assertEqual([r['status'] for r in rows], ['invalid', 'verified'])
        self.assertEqual([c.args[1].step for c in read.call_args_list], [2])

    @patch.object(cp, '_PARALLEL_BYTES', 4)
    def test_selected_fallbacks_duplicates_and_independent_errors(self):
        a, b, small = self.selections([4, 5, 1])
        check = checkpoint_selections.verify_selections
        with patch.object(os, 'sched_getaffinity', return_value={0}), \
                patch('concurrent.futures.ThreadPoolExecutor', side_effect=AssertionError):
            expected = check([a, b, a, small])
        self.assertEqual([r['bytes'] for r in expected['checks']], [4, 5, 4, 1])
        with patch.object(os, 'sched_getaffinity', return_value={0, 1}):
            with patch('concurrent.futures.ThreadPoolExecutor', side_effect=AssertionError):
                self.assertEqual(check([a, small])['checks'], expected['checks'][2:])
            with patch('threading.Thread.start', side_effect=RuntimeError):
                self.assertEqual(check([a, b, a, small]), expected)
            self.assertEqual(check([a, b, a, small]), expected)
            original = os.pread
            with patch.object(os, 'pread', lambda fd, n, offset: original(fd, 1, offset)):
                self.assertEqual(check([a, b]), dict(expected, checks=expected['checks'][:2]))
            (self.out / 'checkpoints-v1/step-1/state').write_bytes(b'yyyy')
            with (self.out / 'checkpoints-v1/step-2/state').open('rb') as locked:
                fcntl.flock(locked, fcntl.LOCK_EX)
                self.assertEqual(check([a, b, a])['checks'],
                                 [dict(status='invalid'), dict(status='unavailable'), dict(status='invalid')])
            with patch.object(cp, '_audit_state', side_effect=OSError):
                self.assertEqual(check([a, b])['checks'], [dict(status='unavailable')]*2)

            def unexpected(root, item):
                if item.step == 1:
                    raise RuntimeError('read failed')
                raise OSError()

            with patch.object(cp, '_audit_state', unexpected), self.assertRaisesRegex(RuntimeError, 'read failed'):
                check([a, b])

    def test_unpublished_write_entries_are_counted_without_opening_or_selecting_them(self):
        root = self.out / 'checkpoints-v1'
        root.mkdir()
        pending = root / ('.writing-' + 'e' * 32)
        pending.mkdir()
        (pending / 'state').write_bytes(b'partial')
        (root / ('.writing-' + 'd' * 32)).symlink_to(pending)
        (root / ('.retiring-' + 'f' * 32)).mkdir()
        with patch.object(cp, '_file', side_effect=AssertionError):
            report = self.audit()
            self.assertEqual(cp.discover(self.out), ())
        self.assertEqual((report['status'], report['count'], report['unpublished_writes']), ('empty', 0, 2))
        self.assertNotIn('.writing-', json.dumps(report))
        item = self.save(9)
        report = self.audit()
        self.assertEqual((report['status'], report['count'], report['unpublished_writes']), ('verified', 1, 2))
        self.assertEqual(cp.discover(self.out), (item,))
        self.assertEqual((pending / 'state').read_bytes(), b'partial')
        with patch.object(cp, '_MAX_ENTRIES', 3), self.assertRaises(cp.CheckpointError):
            self.audit()

    def test_listed_is_not_verified_and_errors_are_local_to_slots(self):
        first = self.save(1)
        second = self.save(2)
        third = self.save(3)
        (self.out / second.path).write_bytes(b'X'*second.size)
        self.assertEqual(cp.discover(self.out), (first, second, third))
        (self.out / third.path).parent.joinpath(third.identity+'.json').write_bytes(b'corrupt')
        with self.assertRaises(cp.CheckpointError):
            cp.discover(self.out)
        report = self.audit()
        self.assertEqual(report['status'], 'incomplete')
        self.assertEqual(report['checkpoints'], [
            dict(step=3, status='invalid'), dict(step=2, status='invalid'),
            dict(step=1, status='verified', identity=first.identity, bytes=first.size)])
        self.assertEqual([p.name for p in self.out.iterdir()], ['checkpoints-v1'])
        (self.out / first.path).write_bytes(b'X'*first.size)
        self.assertTrue(all(r['status'] == 'invalid' for r in self.audit()['checkpoints']))

    def test_foreign_locked_and_linked_states_are_not_read(self):
        a, b, c = self.save(1), self.save(2), self.save(3, run='b'*32)
        target = self.out / a.path
        target.unlink()
        target.symlink_to(self.out / c.path)
        with (self.out / b.path).open('rb') as locked, patch.object(os, 'pread', side_effect=AssertionError):
            fcntl.flock(locked, fcntl.LOCK_EX)
            rows = self.audit()['checkpoints']
        self.assertEqual([r['status'] for r in rows], ['wrong-run', 'unavailable', 'unavailable'])
        self.assertFalse(any('identity' in r for r in rows))

    def test_future_format_and_missing_state_leave_other_results_visible(self):
        self.save(1)
        missing = self.save(2)
        future = self.save(3)
        (self.out / missing.path).unlink()
        slot = (self.out / future.path).parent
        (slot / (future.identity + '.json')).unlink()
        data = b'{"format":"unknown"}'
        (slot / (hashlib.sha256(data).hexdigest() + '.json')).write_bytes(data)
        rows = self.audit()['checkpoints']
        self.assertEqual([r['status'] for r in rows], ['unsupported', 'invalid', 'verified'])

    def test_limits_omit_old_steps_and_charge_failed_reads(self):
        self.assertEqual(self.audit()['status'], 'empty')
        for n in range(10):
            last = self.save(n)
        (self.out / last.path).write_bytes(b'X'*last.size)
        with patch.object(cp, '_AUDIT_BYTES', last.size):
            report = self.audit()
        self.assertEqual((report['count'], report['omitted']), (10, 2))
        self.assertEqual([r['status'] for r in report['checkpoints']], ['invalid']+['over-budget']*7)
        self.assertEqual(self.audit()['checkpoints'][-1]['step'], 2)

    def test_busy_root_and_unrecognized_names_refuse_an_incomplete_inventory(self):
        self.save(4)
        root = self.out/'checkpoints-v1'
        fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                self.audit()
        finally:
            os.close(fd)
        (root/('.writing-'+'0'*32)).mkdir()
        self.assertEqual(self.audit()['status'], 'verified')
        (root/'other').mkdir()
        with self.assertRaises(cp.CheckpointError):
            self.audit()

    def test_replacement_while_reading_fails_closed(self):
        item = self.save(2)
        path = self.out / item.path
        original = os.pread

        def moved(fd, count, offset):
            data = original(fd, count, offset)
            path.rename(self.out/'displaced')
            path.write_bytes(b'Y'*item.size)
            return data

        with patch.object(os, 'pread', side_effect=moved):
            self.assertEqual(self.audit()['checkpoints'], [dict(step=2, status='invalid')])

    def test_only_inactive_committed_recipes_can_request_hashing(self):
        row = dict(id=self.run_id, reference='recipes/train', directory=str(self.out), scratch=False,
                   state='failed', commit='f'*40)
        with patch.object(cp, 'verify_recent', side_effect=AssertionError):
            for changes in [dict(state='running'), dict(state='succeeded'), dict(scratch=True),
                            dict(commit=None), dict(directory=None), dict(reference='steps/train')]:
                with self.assertRaises(ProjectError):
                    continuation.verify_checkpoints(dict(row, **changes))
            with patch.object(continuation.launcher, 'strays', return_value=[1]), self.assertRaises(ProjectError):
                continuation.verify_checkpoints(row)

    def test_latest_verifies_one_slot_or_refuses_even_with_older_usable_states(self):
        self.out = self.out / 'output'
        self.out.mkdir()
        row = dict(id=self.run_id, reference='recipes/train', directory=str(self.out.parent), scratch=False,
                   state='failed', commit='f'*40)
        with self.assertRaisesRegex(ProjectError, 'no published checkpoint'):
            continuation.latest_checkpoint(row)
        self.save(2)
        last = self.save(12)
        (self.out/'checkpoints-v1'/('.writing-'+'c'*32)).mkdir()
        self.assertEqual(continuation.latest_checkpoint(row)['continuation'],
                         dict(step=12, run=self.run_id, identity=last.identity))
        with patch.object(cp, '_AUDIT_BYTES', last.size-1), patch.object(os, 'pread', side_effect=AssertionError):
            with self.assertRaisesRegex(ProjectError, 'byte limit'):
                continuation.latest_checkpoint(row)
        (self.out/last.path).unlink()
        with self.assertRaisesRegex(ProjectError, 'step 12'):
            continuation.latest_checkpoint(row)
        self.save(13, run='b'*32)
        with self.assertRaisesRegex(ProjectError, 'wrong run'):
            continuation.latest_checkpoint(row)
