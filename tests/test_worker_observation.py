"""Worker exit evidence for catalog recovery on Linux."""
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from runs import process_identity, process_status


class WorkerObservation(unittest.TestCase):
    def test_retry_must_establish_cessation(self):
        owner = process_identity(os.getpid())
        live = Path('/proc/self/stat').read_text()
        for second, expected in [(live, 'alive'), (FileNotFoundError(), 'ceased'),
                                 (ProcessLookupError(), 'unknown'), (PermissionError(), 'unknown'),
                                 ('truncated', 'unknown')]:
            reads = [owner['boot_id'], ProcessLookupError(), second]
            with self.subTest(second=second), patch.object(Path, 'read_text', side_effect=reads) as read:
                self.assertEqual(process_status(owner), expected)
                self.assertEqual(read.call_count, 3)

    def test_unavailable_boot_id_does_not_prove_exit(self):
        owner = process_identity(os.getpid())
        with patch.object(Path, 'read_text', side_effect=FileNotFoundError()):
            self.assertEqual(process_status(owner), 'unknown')

    def test_zombie_leader_does_not_establish_exit_for_other_threads(self):
        owner = process_identity(os.getpid())
        fields = ['Z'] + ['0']*16 + ['2', '0', owner['start_ticks']]
        with patch.object(Path, 'read_text', side_effect=[owner['boot_id'], '1 (worker) ' + ' '.join(fields)]):
            self.assertEqual(process_status(owner), 'unknown')
