"""Exercise the checkpoint publication boundary on a local filesystem and in fresh workers."""
import errno
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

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
        digest = hashlib.file_digest

        def change(stream, algorithm):
            value = digest(stream, algorithm)
            stream.seek(0)
            stream.write(b'X')
            stream.flush()
            return value

        with patch.object(hashlib, 'file_digest', change), self.assertRaises(cp.CheckpointError):
            self.publish(3, b'staged')
        self.reopened()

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
