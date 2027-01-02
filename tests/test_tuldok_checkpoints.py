"""Exercise the checkpoint publication boundary on a local filesystem and in fresh workers."""
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from tuldok_log import Logger, TrainingCost, WorkMeter, checkpoints as cp


KEY = 'decoder-v1/data-a/sequential'
READER = """
import sys
from tuldok_log import checkpoints as cp
root, key, identity = sys.argv[1:]
found = cp.discover(root)
assert len(found) == 1 and found[0].identity == identity
with cp.open_checkpoint(root, 2, identity=identity, compatibility=key) as stream:
    sys.stdout.buffer.write(stream.read())
"""


class Checkpoints(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name)
        self.previous = self.publish(2, b'previous')

    def publish(self, step, data, **options):
        return cp.publish(self.output, step, lambda f: f.write(data), compatibility=KEY, **options)

    def load(self, item):
        with cp.open_checkpoint(self.output, item.step, identity=item.identity, compatibility=KEY) as stream:
            self.assertFalse(stream.writable())
            return stream.read()

    def prepared(self, prepare, key=KEY):
        return cp.open_checkpoint(self.output, 2, identity=self.previous.identity, compatibility=key, prepare=prepare)

    @patch.object(cp, '_can_overlap', return_value=True)
    def test_preparation_runs_on_caller_during_digest_and_load_waits_for_both(self, overlap):
        started, ready, verified = threading.Event(), threading.Event(), threading.Event()
        caller = threading.current_thread()
        verify = cp._verify

        def digest(*args):
            self.assertIsNot(threading.current_thread(), caller)
            started.set()
            self.assertTrue(ready.wait(5))
            verify(*args)
            verified.set()

        def prepare():
            self.assertIs(threading.current_thread(), caller)
            self.assertTrue(started.wait(5))
            ready.set()

        with patch.object(cp, '_verify', digest), self.prepared(prepare) as stream:
            self.assertTrue(verified.is_set())
            self.assertEqual(stream.read(), b'previous')
        self.assertTrue(stream.closed)

    def test_preparation_never_exposes_corruption_or_late_edits(self):
        path = self.output / self.previous.path
        called = []
        with self.assertRaisesRegex(cp.CheckpointError, 'Incompatible'), self.prepared(
                lambda: called.append(True), 'different'):
            self.fail('Loaded incompatible bytes')
        self.assertFalse(called)

        def edit():
            called.append(True)
            path.write_bytes(b'modified')

        with patch.object(cp, '_can_overlap', return_value=False), self.assertRaisesRegex(
                cp.CheckpointError, 'changed'), self.prepared(edit):
            self.fail('Loaded changed bytes')
        self.assertEqual(called, [True])
        with patch.object(cp, '_can_overlap', return_value=True), self.assertRaisesRegex(
                cp.CheckpointError, 'digest mismatch'), self.prepared(lambda: None):
            self.fail('Loaded damaged bytes')

    @patch.object(cp, '_can_overlap', return_value=True)
    def test_failed_preparation_joins_verification_and_releases_reader(self, overlap):
        finished = threading.Event()
        verify = cp._verify

        def digest(*args):
            verify(*args)
            finished.set()

        def fail():
            raise RuntimeError('construction failed')

        with patch.object(cp, '_verify', digest), self.assertRaisesRegex(RuntimeError, 'construction failed'):
            with self.prepared(fail):
                self.fail('Entered the loader')
        self.assertTrue(finished.is_set())
        with (self.output / self.previous.path).open('rb') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def stage(self, name='copy'):
        destination = self.output / name
        destination.mkdir()
        with patch.object(cp, '_PARALLEL_BYTES', 1):
            cp.stage_checkpoint(self.output, destination, self.previous)
        return destination / self.previous.path

    def test_short_digest_reads_preserve_offset_and_refuse_truncation(self):
        read = os.preadv
        offsets = []

        def partial(fd, buffers, offset):
            offsets.append(offset)
            return read(fd, [buffers[0][:3]], offset)

        with patch.object(os, 'preadv', partial):
            self.assertEqual(self.load(self.previous), b'previous')
        self.assertEqual(offsets, [0, 3, 6])
        with patch.object(os, 'preadv', return_value=0), self.assertRaisesRegex(cp.CheckpointError, 'Truncated'):
            self.load(self.previous)

    def test_serial_copy_does_not_follow_growth_after_verification(self):
        source = self.output / self.previous.path
        verify = cp._verify

        def append_after_digest(stream, item, before):
            verify(stream, item, before)
            if not stream.writable():
                with source.open('ab') as growing:
                    growing.write(b'extra')

        with patch.object(cp, '_can_overlap', return_value=False), patch.object(
                cp, '_verify', append_after_digest), self.assertRaises(cp.CheckpointError):
            self.stage()
        copy = self.output / 'copy'
        self.assertEqual((copy / self.previous.path).read_bytes(), b'previous')
        self.assertFalse(list(copy.rglob('*.json')))
        with source.open('rb') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_hashing_stops_at_the_checked_length_during_growth(self):
        for operation in ('restore', 'publish', 'readback'):
            with self.subTest(operation=operation):
                source = self.output / self.previous.path
                source.write_bytes(b'previous')
                target = self.output / 'copy' / self.previous.path
                count = []
                digest = hashlib.file_digest

                def grow(reader, algorithm):
                    if operation == 'readback' and not target.stat().st_size:
                        return digest(reader, algorithm)
                    path = {'restore': source, 'publish': published, 'readback': target}[operation]
                    with path.open('ab') as stream:
                        stream.write(b'growth')
                    result = hashlib.new(algorithm)
                    block = bytearray(3)
                    while size := reader.readinto(block):
                        count.append(size)
                        result.update(block[:size])
                    return result

                published = None

                def write(stream):
                    nonlocal published
                    stream.write(b'previous')
                    published = next(self.output.glob('checkpoints-v1/.writing-*/state'))

                with patch.object(hashlib, 'file_digest', grow), patch.object(
                        cp, '_can_overlap', return_value=False), self.assertRaises(cp.CheckpointError):
                    if operation == 'restore':
                        self.load(self.previous)
                    elif operation == 'publish':
                        cp.publish(self.output, 3, write, compatibility=KEY)
                    else:
                        self.stage()
                self.assertEqual(sum(count), self.previous.size)
                if operation == 'restore':
                    with self.assertRaises(cp.CheckpointError):
                        self.load(self.previous)
                    source.write_bytes(b'previous')
                self.assertFalse(list((self.output / 'copy').rglob('*.json')))
                self.assertEqual(cp.discover(self.output), (self.previous,))

    @patch('os.sched_getaffinity', return_value={4, 6})
    def test_staging_overlaps_digest_and_short_reads_on_a_pinned_file(self, affinity):
        started, copying = threading.Event(), threading.Event()
        digest, read = hashlib.file_digest, os.pread
        offsets = []

        def verify(stream, algorithm):
            started.set()
            self.assertTrue(copying.wait(5))
            return digest(stream, algorithm)

        def partial(fd, length, offset):
            self.assertTrue(started.wait(5))
            copying.set()
            offsets.append(offset)
            return read(fd, min(length, 3), offset)

        with patch.object(hashlib, 'file_digest', verify), patch.object(os, 'pread', partial):
            staged = self.stage()
        self.assertEqual(offsets, [0, 3, 6])
        self.assertFalse(staged.samefile(self.output / self.previous.path))
        self.assertEqual(staged.read_bytes(), b'previous')

    @patch('os.sched_getaffinity', return_value={4, 6})
    def test_staging_checks_both_payloads_even_if_the_other_reads_correctly(self, affinity):
        with patch.object(os, 'pread', return_value=b'bad copy'), self.assertRaisesRegex(
                cp.CheckpointError, 'digest mismatch'):
            self.stage('bad-copy')
        self.assertFalse(list((self.output / 'bad-copy').rglob('*.json')))
        self.assertEqual(self.load(self.previous), b'previous')
        (self.output / self.previous.path).write_bytes(b'bad data')
        with patch.object(os, 'pread', return_value=b'previous'), self.assertRaisesRegex(
                cp.CheckpointError, 'digest mismatch'):
            self.stage('bad-source')
        self.assertFalse(list((self.output / 'bad-source').rglob('*.json')))

    @patch('os.sched_getaffinity', return_value={4, 6})
    def test_staging_starts_both_checks_before_writing_receipt(self, affinity):
        barrier = threading.Barrier(2, timeout=4)
        checked = []
        original = cp._verify

        def verify(stream, item, stamp):
            barrier.wait()
            original(stream, item, stamp)
            self.assertFalse(list((self.output / 'copy').rglob('*.json')))
            checked.append(os.fstat(stream.fileno()).st_ino)

        with patch.object(cp, '_verify', verify):
            path = self.stage()
        self.assertCountEqual(checked, [path.stat().st_ino, (self.output / self.previous.path).stat().st_ino])

    def test_staging_reopens_destination_after_writing_receipt(self):
        original = cp._file
        path = self.output / 'copy' / self.previous.path

        def replace(directory, name, *, create=False):
            if create and name.endswith('.json'):
                path.unlink()
                path.write_bytes(b'bad data')
            return original(directory, name, create=create)

        with patch.object(cp, '_file', replace), self.assertRaises(cp.CheckpointError):
            self.stage()
        self.assertEqual(self.load(self.previous), b'previous')

    @patch('os.sched_getaffinity', return_value={4, 6})
    def test_staging_does_not_follow_a_replaced_source(self, affinity):
        read = os.pread
        source = self.output / self.previous.path

        def replace(fd, length, offset):
            source.unlink()
            source.write_bytes(b'replaced')
            return read(fd, length, offset)

        with patch.object(os, 'pread', replace), self.assertRaises(cp.CheckpointError):
            self.stage()
        self.assertEqual((self.output / 'copy' / self.previous.path).read_bytes(), b'previous')

    @patch('os.sched_getaffinity', return_value={4, 6})
    def test_incomplete_staging_does_not_publish_or_hold_the_read_lock(self, affinity):
        with patch.object(os, 'pread', return_value=b''), self.assertRaisesRegex(cp.CheckpointError, 'Incomplete'):
            self.stage('empty')
        self.assertFalse(list((self.output / 'empty').rglob('*.json')))
        with (self.output / self.previous.path).open('rb') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            target = Mock()
            target.write.return_value = 1
            with self.assertRaisesRegex(cp.CheckpointError, 'Incomplete'):
                cp._copy_pinned(stream.fileno(), target, self.previous)

    def test_staging_can_run_serially_with_limited_cpu_or_threads(self):
        caller = threading.current_thread()
        verify = cp._verify

        def serial(*args):
            self.assertIs(threading.current_thread(), caller)
            verify(*args)

        with patch.object(cp, '_verify', serial):
            with patch.object(os, 'sched_getaffinity', return_value={4}):
                self.assertEqual(self.stage('single').read_bytes(), b'previous')
            with patch.object(os, 'sched_getaffinity', side_effect=OSError):
                self.assertEqual(self.stage('unknown').read_bytes(), b'previous')
            with patch.object(os, 'sched_getaffinity', return_value={4, 6}), patch(
                    'concurrent.futures.ThreadPoolExecutor.submit', side_effect=RuntimeError):
                self.assertEqual(self.stage('limited').read_bytes(), b'previous')

    def test_measured_prefix_survives_staging_without_changing_legacy_bytes(self):
        old = dict(step=2, size=8, sha256=hashlib.sha256(b'previous').hexdigest(), compatibility=KEY,
                   run_id=os.environ.get('TULDOK_RUN_ID'), parent=None, format='tuldok_checkpoint_v1')
        encoded = (json.dumps(old, sort_keys=True, separators=(',', ':')) + '\n').encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(), self.previous.identity)
        self.assertIsNone(self.previous.window)
        meter = WorkMeter('matrix', 'images', training=TrainingCost('dense', 'base', 123, 2), precision='fp32')
        with meter.step() as step:
            step.compute(4)
        window = meter.summary()
        writer = cp.CheckpointWriter(self.output, compatibility=KEY)
        item = writer.save(3, lambda f: f.write(b'next'), window=window)
        window['units'] += 1
        item.window['training']['variant'] = 'changed'
        self.assertEqual(item.window, meter.summary())
        staged = self.output / 'staged'
        staged.mkdir()
        cp.stage_checkpoint(self.output, staged, item)
        self.assertEqual(cp.inspect_checkpoint(staged, 3), item)
        self.assertEqual(self.load(item), b'next')
        receipt = (staged / item.path).with_name(item.identity + '.json')
        content = json.loads(receipt.read_bytes())
        self.assertEqual(content['window'], meter.summary())
        content['window']['units'] += 1
        receipt.write_text(json.dumps(content))
        with self.assertRaises(cp.CheckpointError):
            cp.inspect_checkpoint(staged, 3)
        content['window']['training']['total_flops'] = '1'
        encoded = (json.dumps(content, sort_keys=True, separators=(',', ':')) + '\n').encode()
        receipt.write_bytes(encoded)
        receipt.rename(receipt.with_name(hashlib.sha256(encoded).hexdigest() + '.json'))
        with self.assertRaisesRegex(cp.CheckpointError, 'Training estimate'):
            cp.inspect_checkpoint(staged, 3)

    def test_invalid_work_cannot_publish_a_checkpoint(self):
        meter = WorkMeter('matrix', 'images')
        with meter.step() as step:
            step.compute(4)
        for window in [meter.summary(), {}, {'steps': True}]:
            with self.subTest(window=window), self.assertRaises(cp.CheckpointError):
                self.publish(4, b'next', window=window)
        self.assertEqual(cp.discover(self.output), (self.previous,))

    def reopened(self):
        result = subprocess.run([sys.executable, '-S', '-c', READER, self.output, KEY, self.previous.identity],
                                check=True, timeout=15, capture_output=True)
        self.assertEqual(result.stdout, b'previous')

    def test_identity_ancestry_and_explicit_compatibility(self):
        with patch.dict(os.environ, TULDOK_RUN_ID='a' * 32):
            current = self.publish(10, b'new', parent=self.previous)
        self.assertEqual(cp.discover(self.output), (self.previous, current))
        self.assertEqual((current.run_id, current.parent), ('a' * 32, self.previous.identity))
        self.assertEqual(self.load(current), b'new')
        self.assertEqual(self.load(self.previous), b'previous')
        for key, identity in [('changed', current.identity), (KEY, self.previous.identity)]:
            with self.assertRaises(cp.CheckpointError):
                with cp.open_checkpoint(self.output, 10, compatibility=key, identity=identity):
                    self.fail('unexpected handoff')
        with self.assertRaises(FileNotFoundError):
            with cp.open_checkpoint(self.output, 11, compatibility=KEY, identity=current.identity):
                self.fail('missing selection must never fall back')
        with self.assertRaises(cp.CheckpointError):
            cp.publish(self.output, 11, lambda f: f.write(b'bad'), compatibility='changed', parent=current)

    def test_legacy_log_entries_have_no_restore_authority(self):
        with Logger(self.output) as log:
            log.checkpoint(999, '../missing.pt')
            log.checkpoint(self.previous.step, self.previous.path)
        self.reopened()

    def test_discovery_is_bounded_without_preventing_explicit_restore(self):
        self.publish(3, b'new')
        with patch.object(cp, '_MAX_ENTRIES', 1):
            with self.assertRaisesRegex(cp.CheckpointError, 'Too many'):
                cp.discover(self.output)
            self.assertEqual(self.load(self.previous), b'previous')

    def test_changed_payload_with_same_size_cannot_be_loaded(self):
        current = self.publish(5, b'updated')
        (self.output / current.path).write_bytes(b'changed')
        with self.assertRaisesRegex(cp.CheckpointError, 'digest'):
            self.load(current)
        self.assertEqual(self.load(self.previous), b'previous')

    def test_change_during_hashing_prevents_publication(self):
        digest = cp._state_digest

        def change(stream, size):
            value = digest(stream, size)
            stream.seek(0)
            stream.write(b'X')
            stream.flush()
            return value

        with patch.object(cp, '_state_digest', change), self.assertRaises(cp.CheckpointError):
            self.publish(3, b'staged')
        self.reopened()

    @patch.object(cp, '_can_overlap', return_value=True)
    def test_large_save_waits_for_both_sync_and_hash_before_the_manifest(self, overlap):
        sync, digest = os.fsync, hashlib.file_digest
        for step, first in enumerate(('sync', 'digest'), 3):
            started = threading.Barrier(2)
            done = threading.Event()
            finished = []
            payload = []

            def write(stream):
                payload.append(os.fstat(stream.fileno()))
                stream.write(b'payload')

            def complete(phase, operation, *args):
                started.wait(timeout=5)
                if phase != first:
                    self.assertTrue(done.wait(5))
                value = operation(*args)
                finished.append(phase)
                done.set()
                return value

            def flush(fd):
                if payload and os.path.samestat(os.fstat(fd), payload[0]):
                    return complete('sync', sync, fd)
                return sync(fd)

            def receipt(item):
                self.assertCountEqual(finished, ['sync', 'digest'])
                return manifest(item)

            manifest = cp.Checkpoint._manifest
            with patch.object(cp.Checkpoint, '_manifest', receipt), \
                    patch.object(os, 'fsync', flush), patch.object(
                        hashlib, 'file_digest', lambda *args: complete('digest', digest, *args)):
                item = cp.publish(self.output, step, write, compatibility=KEY)
            self.assertEqual(finished[0], first)
            self.assertEqual(self.load(item), b'payload')

    @patch.object(cp, '_can_overlap', return_value=True)
    def test_failed_parallel_save_preserves_prior_checkpoint_and_releases_slot(self, overlap):
        writer = cp.CheckpointWriter(self.output, compatibility=KEY, keep_last=1)
        prior = writer.save(3, lambda stream: stream.write(b'first'))
        sync = os.fsync
        payload = []

        def write(stream):
            payload.append(os.fstat(stream.fileno()))
            stream.write(b'next')

        def fail(fd):
            if payload and os.path.samestat(os.fstat(fd), payload[-1]):
                raise OSError(errno.ENOSPC, 'state sync')
            sync(fd)

        failures = [(patch.object(os, 'fsync', fail), 'state sync'),
                    (patch.object(hashlib, 'file_digest', side_effect=OSError('read state')), 'read state')]
        for failure, message in failures:
            with failure, self.assertRaisesRegex(OSError, message):
                writer.save(4, write)
            self.assertEqual(cp.discover(self.output), (self.previous, prior))
            self.assertEqual(self.load(prior), b'first')
            self.assertFalse(list(self.output.rglob('.writing-*')))
        final = writer.save(4, lambda stream: stream.write(b'next'))
        self.assertEqual(final.parent, prior.identity)
        self.assertEqual(self.load(final), b'next')

    @patch.object(cp, '_can_overlap', return_value=True)
    def test_same_length_edit_during_sync_prevents_publication(self, overlap):
        sync = os.fsync
        state = []

        def write(stream):
            state.append(os.fstat(stream.fileno()))
            stream.write(b'payload')

        def change(fd):
            if state and os.path.samestat(os.fstat(fd), state[0]):
                os.pwrite(fd, b'changed', 0)
                os.utime(fd, ns=(1, 1))
            sync(fd)

        with patch.object(os, 'fsync', change), self.assertRaisesRegex(cp.CheckpointError, 'changed'):
            cp.publish(self.output, 3, write, compatibility=KEY)
        self.reopened()

    def test_thread_limit_preserves_serial_save_and_rewound_stream(self):
        def write(stream):
            stream.write(b'first')
            stream.seek(0)
            stream.write(b'F')

        with patch.object(cp, '_can_overlap', return_value=True), patch(
                'concurrent.futures.ThreadPoolExecutor.submit', side_effect=RuntimeError) as submit:
            item = cp.publish(self.output, 3, write, compatibility=KEY)
            submit.assert_called_once()
        self.assertEqual(self.load(item), b'First')

    def test_damage_of_newest_does_not_prevent_explicit_recovery_of_older(self):
        latest = self.publish(3, b'new')
        path = self.output / latest.path
        receipt, = path.parent.glob('*.json')
        doc = json.loads(receipt.read_text())
        doc['compatibility'] = 'other'
        receipt.write_text(json.dumps(doc))
        with self.assertRaises(cp.CheckpointError):
            cp.discover(self.output)
        with self.assertRaises(cp.CheckpointError):
            self.load(latest)
        self.assertEqual(cp.inspect_checkpoint(self.output, 2), self.previous)
        self.assertEqual(self.load(self.previous), b'previous')

    def test_refuse_symlinks_and_truncation(self):
        latest = self.publish(3, b'new')
        path = self.output / latest.path
        path.write_bytes(b'n')
        with self.assertRaises(cp.CheckpointError):
            self.load(latest)
        other = self.output / 'other'
        other.write_bytes(b'new')
        path.unlink()
        path.symlink_to(other)
        with self.assertRaises((cp.CheckpointError, OSError)):
            self.load(latest)
        folder = path.parent
        folder.rename(self.output / 'elsewhere')
        folder.symlink_to(self.output / 'elsewhere')
        with self.assertRaises((cp.CheckpointError, OSError)):
            self.load(latest)
        self.assertEqual(self.load(self.previous), b'previous')

    def test_empty_or_failed_writes_are_not_published(self):
        with self.assertRaises(cp.CheckpointError):
            self.publish(3, b'')

        def full(stream):
            stream.write(b'partial')
            raise OSError(errno.ENOSPC, 'disk full')

        with self.assertRaises(OSError) as caught:
            cp.publish(self.output, 3, full, compatibility=KEY)
        self.assertEqual(caught.exception.errno, errno.ENOSPC)
        self.reopened()
        self.assertEqual(self.load(self.publish(3, b'complete')), b'complete')

    def test_sync_failure_before_publication_preserves_previous(self):
        for synced in range(4):  # output, state, manifest, staging directory
            calls = [None] * synced + [OSError(errno.ENOSPC, 'no space')]
            with self.subTest(synced=synced), patch.object(os, 'fsync', side_effect=calls):
                with self.assertRaises(OSError):
                    self.publish(3, b'new')
            self.reopened()

    def test_retention_only_retires_own_older_saves_after_success(self):
        writer = cp.CheckpointWriter(self.output, compatibility=KEY, parent=self.previous, keep_last=2)
        first = writer.save(3, lambda f: f.write(b'first'))
        second = writer.save(4, lambda f: f.write(b'second'))
        with self.assertRaises(cp.CheckpointError):
            writer.save(5, lambda f: None)
        self.assertEqual(cp.discover(self.output), (self.previous, first, second))
        third = writer.save(5, lambda f: f.write(b'third'))
        self.assertEqual(cp.discover(self.output), (self.previous, second, third))
        self.assertEqual((second.parent, third.parent), (first.identity, second.identity))
        self.assertFalse((self.output / first.path).exists())
        self.assertEqual(self.load(third), b'third')

    def test_a_reader_pins_its_checkpoint_and_retention_can_be_retried(self):
        writer = cp.CheckpointWriter(self.output, compatibility=KEY, keep_last=1)
        first = writer.save(3, lambda f: f.write(b'first'))
        with cp.open_checkpoint(self.output, 3, identity=first.identity, compatibility=KEY) as stream:
            with self.assertRaises(cp.RetentionError) as caught:
                writer.save(4, lambda f: f.write(b'second'))
            self.assertEqual(stream.read(), b'first')
            second = caught.exception.published
            self.assertEqual(self.load(second), b'second')
        writer.prune()
        self.assertEqual(cp.discover(self.output), (self.previous, second))

    def test_retention_preserves_modified_evidence_and_the_new_checkpoint(self):
        writer = cp.CheckpointWriter(self.output, compatibility=KEY, keep_last=1)
        first = writer.save(3, lambda f: f.write(b'first'))
        changed = self.output / first.path
        changed.write_bytes(b'other')
        with self.assertRaises(cp.RetentionError) as caught:
            writer.save(4, lambda f: f.write(b'new'))
        self.assertEqual(changed.read_bytes(), b'other')
        self.assertEqual(self.load(caught.exception.published), b'new')
        self.assertEqual(self.load(self.previous), b'previous')

    def test_parent_sync_failure_reports_uncertain_publication(self):
        sync = os.fsync
        path = (self.output / self.previous.path).parent.parent

        def fail_parent(fd):
            if os.path.samestat(os.fstat(fd), path.stat()):
                raise OSError(errno.EIO, 'disk error')
            sync(fd)

        with patch.object(os, 'fsync', fail_parent), self.assertRaises(cp.PublicationUncertain):
            self.publish(3, b'new')
        earlier, newer = cp.discover(self.output)
        self.assertEqual(self.load(earlier), b'previous')
        self.assertEqual(self.load(newer), b'new')
        with self.assertRaises(FileExistsError):
            self.publish(3, b'replacement')

    def test_writer_dies_in_staging_and_same_step_can_be_retried(self):
        code = """
import os, sys
from tuldok_log import checkpoints as cp
def crash(f):
    f.write(b'incomplete')
    f.flush()
    os._exit(70)
cp.publish(sys.argv[1], 3, crash, compatibility=sys.argv[2])
"""
        dead = subprocess.run([sys.executable, '-S', '-c', code, self.output, KEY], timeout=15)
        self.assertEqual(dead.returncode, 70)
        self.reopened()
        self.assertEqual(self.load(self.publish(3, b'complete')), b'complete')

    def test_process_loss_after_sync_and_digest_before_join_leaves_no_receipt(self):
        code = """
import hashlib, os, sys, threading
from tuldok_log import checkpoints as cp
done = threading.Event()
sync, digest = os.fsync, hashlib.file_digest
def crash(fd):
    sync(fd)
    if threading.current_thread() is not threading.main_thread():
        os._exit(71 if done.wait(5) else 72)
def read(*args):
    result = digest(*args)
    done.set()
    return result
os.sched_getaffinity = lambda pid: {0, 1}
os.fsync, hashlib.file_digest = crash, read
cp.publish(sys.argv[1], 3, lambda f: f.truncate(64 << 20), compatibility=sys.argv[2])
"""
        dead = subprocess.run([sys.executable, '-S', '-c', code, self.output, KEY], timeout=15)
        self.assertEqual(dead.returncode, 71)
        self.reopened()
        staged, = (self.output / 'checkpoints-v1').glob('.writing-*')
        self.assertEqual([p.name for p in staged.iterdir()], ['state'])
        self.assertEqual(self.load(self.publish(3, b'retry')), b'retry')

    def test_concurrent_writers_never_replace_a_published_step(self):
        code = """
import sys, time
from pathlib import Path
from tuldok_log import checkpoints as cp
root, key, which = sys.argv[1:]
def wait(f):
    f.write(which.encode())
    Path(root, which).touch()
    while not Path(root, 'go').exists():
        time.sleep(.01)
try:
    cp.publish(root, 3, wait, compatibility=key)
except FileExistsError:
    sys.exit(42)
"""
        import time
        children = []
        try:
            for name in ('first', 'second'):
                children.append(subprocess.Popen([sys.executable, '-S', '-c', code, self.output, KEY, name]))
            deadline = time.monotonic() + 10
            while not all((self.output / name).exists() for name in ('first', 'second')):
                if time.monotonic() > deadline or any(p.poll() is not None for p in children):
                    self.fail('both writers must reach staging')
                time.sleep(.01)
            self.reopened()
            (self.output / 'go').touch()
            statuses = [p.wait(timeout=10) for p in children]
            self.assertEqual(sorted(statuses), [0, 42])
            latest = cp.discover(self.output)[-1]
            self.assertEqual(self.load(latest), [b'first', b'second'][statuses.index(0)])
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=10)
