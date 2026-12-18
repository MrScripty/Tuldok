"""Output verification includes all reachable bytes and reuses stable local file hashes."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest

from tuldok_project import integrity


class LocalProducts(unittest.TestCase):
    def test_large_file_warm_reuse_and_replacement_with_old_timestamp(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / 'large'
            data = b'a' * (3 * 1024 * 1024 + 1)
            file.write_bytes(data)
            timestamp = file.stat().st_mtime_ns
            self.assertEqual(integrity.file_digest(file), hashlib.sha256(data).digest())
            original = integrity.tree_digest(root)
            misses = integrity._digest.cache_info().misses
            self.assertEqual(integrity.tree_digest(root), original)
            self.assertEqual(integrity._digest.cache_info().misses, misses)
            other = root / 'replacement'
            other.write_bytes(data[:-1] + b'x')
            os.utime(other, ns=(timestamp, timestamp))
            other.replace(file)
            self.assertNotEqual(integrity.tree_digest(root), original)
            file.write_bytes(data)
            self.assertEqual(integrity.tree_digest(root), original)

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
