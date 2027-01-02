"""Output verification includes all reachable bytes and reuses stable local file hashes."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from tuldok_project import integrity


class LocalProducts(unittest.TestCase):
    def test_edit_while_waiting_for_prefetch_cannot_reuse_the_first_digest(self):
        for capacity in (0, 2):
            cache = integrity._FileDigests()
            self.addCleanup(cache.close)
            with self.subTest(capacity=capacity), tempfile.TemporaryDirectory() as temp, \
                    mock.patch.object(integrity, '_files', cache), mock.patch.object(integrity, 'RECENT', capacity), \
                    mock.patch.object(integrity, 'PARALLEL_BYTES', 1):
                root = Path(temp)
                target = root / 'first'
                target.write_bytes(b'old')
                (root / 'second').write_bytes(b'other')
                stamp = integrity._identity(target.stat())

                def prefetch():
                    integrity.ReadAhead([root])()
                    self.assertEqual(cache.known(target, stamp), hashlib.sha256(b'old').digest())
                    target.write_bytes(b'new')
                    os.utime(target, ns=(stamp[3], stamp[3]))
                    self.assertNotEqual(integrity._identity(target.stat()), stamp)

                with self.assertRaises(OSError):
                    integrity.tree_digest(root, ahead=prefetch)
                self.assertEqual(integrity.file_digest(target), hashlib.sha256(b'new').digest())

    def test_growing_files_stop_at_the_observed_size_even_during_capture(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / 'data'
            fstat = os.fstat
            for capture in (None, bytearray()):
                file.write_bytes(b'abc')
                identity = integrity._identity(file.stat())
                with self.subTest(capture=capture is not None), file.open('rb', buffering=0) as stream:
                    def grow(fd):
                        observed = fstat(fd)
                        if observed.st_size == 3:
                            with file.open('ab') as out:
                                out.write(b'changed')
                        return observed

                    with mock.patch('os.fstat', grow), self.assertRaises(OSError):
                        integrity._stream_digest(stream, identity, capture=capture, limit=100)
                    self.assertEqual(stream.tell(), 3)
                    if capture is not None:
                        self.assertEqual(capture, b'abc')

    def test_truncated_read_cannot_supply_a_digest_even_with_an_old_stat(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / 'data'
            file.write_bytes(b'abc')
            before = file.stat()
            file.write_bytes(b'a')
            with file.open('rb') as stream, mock.patch('os.fstat', return_value=before), self.assertRaises(OSError):
                integrity._stream_digest(stream, integrity._identity(before))

    def test_prefetch_limit_never_limits_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            roots = [Path(temp)/name for name in ('first', 'second', 'last')]
            for root in roots:
                root.mkdir()
                (root/'file').write_bytes(b'original')
            expected = integrity.tree_digest(roots[0])
            integrity._files.close()
            (roots[2]/'file').write_bytes(b'changed')
            ahead = integrity.ReadAhead(roots, max_pending=2)
            with mock.patch.object(integrity, 'PARALLEL_BYTES', 1), \
                    mock.patch.object(ahead, '_read', wraps=ahead._read) as reads:
                self.assertEqual(integrity.tree_digest(roots[0], ahead=ahead), expected)
                self.assertEqual(reads.call_count, 2)
                self.assertEqual(integrity.tree_digest(roots[1], ahead=ahead), expected)
                self.assertNotEqual(integrity.tree_digest(roots[2], ahead=ahead), expected)
                self.assertEqual(reads.call_count, 2)

    def test_verification_still_reads_each_file_when_workers_cannot_start(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            expected = hashlib.sha256(b'tuldok-output-v1\0')
            for name in ('a', 'b'):
                data = name.encode() * (integrity.PARALLEL_BYTES // 2)
                (root / name).write_bytes(data)
                expected.update(b'f' + name.encode() + b'\0' + hashlib.sha256(data).digest())
            with mock.patch('threading.Thread.start', side_effect=RuntimeError("can't start new thread")) as start:
                self.assertEqual(integrity.tree_digest(root), expected.hexdigest())
                start.assert_called()
            (root / 'a').write_bytes(b'changed')
            with self.assertRaises(OSError):
                integrity.verified_files(root, expected.hexdigest(), [], limit=0)

    def test_publish_only_selected_file_digests_from_a_complete_verified_walk(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ('data', 'counts', 'log'):
                (root / name).write_text(name)
            expected = integrity.tree_digest(root)
            leaves = dict.fromkeys(['data', 'counts'])
            captured = integrity.verified_files(root, expected, ['counts'], limit=8, digests=leaves)
            self.assertEqual(captured, {'counts': b'counts'})
            self.assertEqual(leaves, {name: hashlib.sha256(name.encode()).hexdigest() for name in ('data', 'counts')})
            (root / 'log').write_text('old')
            leaves = {'data': None}
            with self.assertRaises(OSError):
                integrity.verified_files(root, expected, [], limit=0, digests=leaves)
            self.assertEqual(leaves, {'data': None})

    def test_optional_display_limit_still_checks_every_byte(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'trace').write_bytes(b'abcd')
            expected = integrity.tree_digest(root)
            files = integrity.verified_files(root, expected, ['trace', 'absent'], limit=3, optional=True)
            self.assertEqual(files, dict(trace=None, absent=None))
            with self.assertRaises(ValueError):
                integrity.verified_files(root, expected, ['trace'], limit=3)
            (root / 'trace').write_bytes(b'abce')
            with self.assertRaises(OSError):
                integrity.verified_files(root, expected, ['trace'], limit=3, optional=True)

    def test_large_file_warm_reuse_and_replacement_with_old_timestamp(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / 'large'
            data = b'a' * (3 * 1024 * 1024 + 1)
            file.write_bytes(data)
            timestamp = file.stat().st_mtime_ns
            self.assertEqual(integrity.file_digest(file), hashlib.sha256(data).digest())
            original = integrity.tree_digest(root)
            with mock.patch('os.open', wraps=os.open) as reads:
                self.assertEqual(integrity.tree_digest(root), original)
                reads.assert_not_called()
            other = root / 'replacement'
            other.write_bytes(data[:-1] + b'x')
            os.utime(other, ns=(timestamp, timestamp))
            other.replace(file)
            self.assertNotEqual(integrity.tree_digest(root), original)
            file.write_bytes(data)
            self.assertEqual(integrity.tree_digest(root), original)

    def test_sorted_scans_above_the_old_capacity_only_read_changed_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for index in range(8193):
                (root / str(index)).write_bytes(b'abc')
            original = integrity.tree_digest(root)
            with mock.patch('os.open', wraps=os.open) as reads:
                self.assertEqual(integrity.tree_digest(root), original)
                self.assertEqual(reads.call_count, 0)
                file = root / '4000'
                stamp = file.stat().st_mtime_ns
                file.write_bytes(b'def')
                os.utime(file, ns=(stamp, stamp))
                self.assertNotEqual(integrity.tree_digest(root), original)
                self.assertEqual(reads.call_count, 1)
                self.assertEqual(Path(reads.call_args.args[0]), file)

    def test_overflow_reuses_both_tiers_and_only_opens_sqlite_when_needed(self):
        cache = integrity._FileDigests()
        self.addCleanup(cache.close)
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(integrity, '_files', cache), \
                mock.patch.object(integrity, 'RECENT', 2):
            root = Path(temp)
            a, b, c = [root/name for name in 'abc']
            for file in (a, b):
                file.write_bytes(b'first')
                integrity.file_digest(file)
            a.write_bytes(b'other')
            self.assertEqual(integrity.file_digest(a), hashlib.sha256(b'other').digest())
            self.assertIsNone(cache.db)
            c.write_bytes(b'first')
            first = integrity.tree_digest(root)
            self.assertEqual(len(cache.recent), 2)
            self.assertEqual(cache.db.execute('SELECT count(*) FROM hashes').fetchone(), (1,))
            with mock.patch.object(integrity, '_digest', wraps=integrity._digest) as reads:
                self.assertEqual(integrity.tree_digest(root), first)
                self.assertEqual(reads.call_count, 0)
                a.write_bytes(b'first')
                c.write_bytes(b'other')
                second = integrity.tree_digest(root)
                self.assertNotEqual(second, first)
                self.assertEqual(reads.call_count, 2)
                self.assertEqual(integrity.tree_digest(root), second)
                self.assertEqual(reads.call_count, 2)
                cache.close()
                self.assertIsNone(cache.db)
                self.assertEqual(integrity.tree_digest(root), second)
                self.assertEqual(reads.call_count, 5)

    def test_unavailable_index_retains_memory_hits_and_reads_every_overflow_miss(self):
        import sqlite3
        cache = integrity._FileDigests()
        self.addCleanup(cache.close)
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(integrity, '_files', cache), \
                mock.patch.object(integrity, 'RECENT', 1), \
                mock.patch.object(cache, '_connect', side_effect=sqlite3.OperationalError) as opening:
            root = Path(temp)
            for name in ('first', 'second'):
                (root/name).write_bytes(b'abc')
            integrity.file_digest(root/'first')
            opening.assert_not_called()
            original = integrity.tree_digest(root)
            with mock.patch.object(integrity, '_digest', wraps=integrity._digest) as reads:
                self.assertEqual(integrity.tree_digest(root), original)
                self.assertEqual(reads.call_count, 1)
                (root/'second').write_bytes(b'xyz')
                self.assertNotEqual(integrity.tree_digest(root), original)
                self.assertEqual(reads.call_count, 2)
            opening.assert_called_once()

    def test_parallel_hashing_spills_only_the_excess_and_reuses_all_entries(self):
        cache = integrity._FileDigests()
        self.addCleanup(cache.close)
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(integrity, '_files', cache), \
                mock.patch.object(integrity, 'RECENT', 3), mock.patch.object(integrity, 'PARALLEL_BYTES', 1):
            root = Path(temp)
            for i in range(21):
                (root/str(i)).write_bytes(bytes([i]))
            first = integrity.tree_digest(root, ahead=integrity.ReadAhead([root]))
            self.assertEqual(len(cache.recent), 3)
            self.assertEqual(cache.db.execute('SELECT count(*) FROM hashes').fetchone(), (18,))
            with mock.patch.object(integrity, '_digest', side_effect=AssertionError):
                self.assertEqual(integrity.tree_digest(root), first)

    def test_an_exhausted_cache_keeps_hits_and_checks_every_miss(self):
        cache = integrity._FileDigests()
        self.addCleanup(cache.close)
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(integrity, '_files', cache), \
                mock.patch.object(integrity, 'RECENT', 0):
            root = Path(temp)
            for i in range(100):
                (root / str(i)).write_bytes(b'abc')
            integrity.file_digest(root / '0')
            # Force a real SQLITE_FULL in a small tree.
            pages = cache.db.execute('PRAGMA page_count').fetchone()[0]
            cache.db.execute(f'PRAGMA max_page_count = {pages}')
            first = integrity.tree_digest(root)
            with mock.patch('os.open', wraps=os.open) as reads:
                self.assertEqual(integrity.tree_digest(root), first)
                self.assertGreater(reads.call_count, 0)
                self.assertLess(reads.call_count, 100)
            (root / '0').write_bytes(b'xyz')
            self.assertNotEqual(integrity.tree_digest(root), first)

    def test_links_special_files_and_empty_directories(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            empty = integrity.tree_digest(root)
            nested = root / 'folder'
            nested.mkdir()
            self.assertNotEqual(integrity.tree_digest(root), empty)
            (nested / 'back').symlink_to(root)
            with self.assertRaisesRegex(OSError, 'regular file'):
                integrity.tree_digest(root)
            (nested / 'back').unlink()
            os.mkfifo(nested / 'pipe')
            with self.assertRaisesRegex(OSError, 'regular file'):
                integrity.tree_digest(root)
