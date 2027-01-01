"""All verified steps must still match their slots after the last payload read."""
import fcntl
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from tuldok_log import checkpoints as cp


class RecentReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.run_id = 'f'*32
        with patch.dict(os.environ, TULDOK_RUN_ID=self.run_id):
            writer = cp.CheckpointWriter(self.out, compatibility='review')
            self.first = writer.save(1, lambda f: f.write(b'one'))
            self.last = writer.save(2, lambda f: f.write(b'two'))

    def during_second_read(self, action):
        read = os.pread
        first = (self.out/self.first.path).stat().st_ino

        def change(fd, size, offset):
            value = read(fd, size, offset)
            if os.fstat(fd).st_ino == first:
                action()
            return value

        with patch.object(os, 'pread', change):
            return cp.verify_recent(self.out, self.run_id)

    def test_recheck_the_newest_payload_after_older_reads(self):
        path = self.out/self.last.path
        report = self.during_second_read(lambda: path.write_bytes(b'bad'))
        self.assertEqual(report['checkpoints'][0], dict(step=2,status='invalid'))
        self.assertEqual(report['checkpoints'][1]['identity'],self.first.identity)
        self.assertEqual(report['status'],'incomplete')

    def test_recheck_the_newest_receipt_after_older_reads(self):
        path = (self.out/self.last.path).parent/(self.last.identity+'.json')
        report = self.during_second_read(lambda: path.write_bytes(b'{}'))
        self.assertEqual(report['checkpoints'][0],dict(step=2,status='invalid'))

    def test_replaced_inventory_cannot_verify_the_detached_tree(self):
        def replace():
            root = self.out/'checkpoints-v1'
            root.rename(self.out/'old')
            root.mkdir()
        with self.assertRaises(cp.CheckpointError):
            self.during_second_read(replace)

    def test_two_readers_share_the_budget_and_keep_root_locked(self):
        real = os.pread
        barrier = threading.Barrier(2)
        readers = set()
        root = os.open(self.out/'checkpoints-v1', os.O_DIRECTORY)
        self.addCleanup(os.close, root)

        def read(fd, count, offset):
            readers.add(threading.get_ident())
            with self.assertRaises(BlockingIOError):
                fcntl.flock(root, fcntl.LOCK_EX | fcntl.LOCK_NB)
            barrier.wait(timeout=5)
            return real(fd, count, offset)

        with patch.object(cp, '_PARALLEL_BYTES', 1), patch.object(os, 'sched_getaffinity', return_value={0, 1}):
            with patch.object(os, 'pread', read):
                report = cp.verify_recent(self.out, self.run_id)
            self.assertEqual(len(readers), 2)
            self.assertEqual(report['status'], 'verified')
            self.assertEqual([r['step'] for r in report['checkpoints']], [2, 1])
            fcntl.flock(root, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(root, fcntl.LOCK_UN)
            with patch.object(cp, '_AUDIT_BYTES', 3), patch.object(threading.Thread, 'start', side_effect=AssertionError):
                rows = cp.verify_recent(self.out,self.run_id)['checkpoints']
            self.assertEqual([row['status'] for row in rows], ['verified','over-budget'])

    def test_parallel_errors_are_local_and_do_not_leak_stamps(self):
        def read(fd, count, offset):
            if os.fstat(fd).st_ino == (self.out/self.first.path).stat().st_ino:
                raise OSError('failed read')
            return b''

        with patch.object(cp, '_PARALLEL_BYTES', 1), patch.object(os, 'sched_getaffinity', return_value={0, 1}):
            with patch.object(os, 'pread', read):
                report = cp.verify_recent(self.out, self.run_id)
            self.assertEqual(report['checkpoints'], [dict(step=2,status='invalid'),dict(step=1,status='unavailable')])
            (self.out/self.last.path).write_bytes(b'bad')
            rows = cp.verify_recent(self.out,self.run_id)['checkpoints']
            self.assertEqual(rows[0], dict(step=2,status='invalid'))
            self.assertEqual(rows[1], dict(step=1,status='verified',bytes=3,identity=self.first.identity))

    def test_serial_when_cpu_or_worker_unavailable(self):
        expected = cp.verify_recent(self.out, self.run_id)
        with patch.object(cp, '_PARALLEL_BYTES', 1):
            for cpus in [{0}, {0, 1}]:
                with patch.object(os, 'sched_getaffinity', return_value=cpus), \
                        patch.object(threading.Thread,'start',side_effect=RuntimeError) as start, \
                        patch.object(os, 'pread', wraps=os.pread) as reads:
                    self.assertEqual(cp.verify_recent(self.out,self.run_id),expected)
                    self.assertEqual(start.call_count,len(cpus)-1)
                    self.assertEqual(reads.call_count,2)

    def test_newer_slot_appearing_during_payload_check_requires_another_review(self):
        slot = (self.out/self.last.path).parent
        waiting = self.out/'waiting'
        slot.rename(waiting)
        with self.assertRaisesRegex(cp.CheckpointError, 'inventory changed'):
            self.during_second_read(lambda: waiting.rename(slot))
        report = cp.verify_recent(self.out, self.run_id)
        self.assertEqual([row['step'] for row in report['checkpoints']], [2, 1])

    def test_a_change_to_an_omitted_slot_still_changes_the_inventory(self):
        root = self.out/'checkpoints-v1'
        (root/'step-0').mkdir()
        with patch.object(cp, '_AUDIT_STEPS', 2), self.assertRaisesRegex(cp.CheckpointError, 'inventory changed'):
            self.during_second_read(lambda: (root/'step-0').rmdir())

    def test_new_private_write_is_counted_only_after_fresh_review(self):
        pending = self.out/'checkpoints-v1'/('.writing-'+'a'*32)
        with self.assertRaisesRegex(cp.CheckpointError, 'inventory changed'):
            self.during_second_read(pending.mkdir)
        self.assertEqual(cp.verify_recent(self.out, self.run_id)['unpublished_writes'], 1)

    def test_discovery_checks_membership_after_reading_receipts(self):
        inspect = cp._inspect

        def added(root, step):
            item = inspect(root, step)
            if step == 2:
                (self.out/'checkpoints-v1'/'other').mkdir()
            return item

        with patch.object(cp, '_inspect', added), self.assertRaisesRegex(cp.CheckpointError, 'Unrecognized'):
            cp.discover(self.out)

    def test_an_empty_inventory_must_still_be_absent_at_return(self):
        empty = self.out/'empty'
        empty.mkdir()
        with self.assertRaisesRegex(cp.CheckpointError, 'inventory changed'):
            with cp._inventory(empty) as (_, steps, _):
                self.assertEqual(steps, [])
                (empty/'checkpoints-v1').mkdir()
        self.assertEqual(cp.discover(empty), ())
