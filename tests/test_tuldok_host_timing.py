"""Timing a trainer update through the public probes and training log."""
import tempfile
import time
import unittest
from unittest.mock import mock_open, patch

from tuldok_log import Logger, probes
from tuldok_project import training


class HostTiming(unittest.TestCase):
    def test_elapsed_and_calling_thread_time_reach_the_training_reader(self):
        with tempfile.TemporaryDirectory() as folder, Logger(folder) as log:
            with probes.host_timing() as reading:
                time.sleep(0.01)
            log.log(1, **reading)
            report = training.overview(training.Run('test', 'running', folder))
            values = {s['name']: s['last'] for s in report['series']}
            self.assertGreaterEqual(values['host_elapsed_s'], 0.009)
            self.assertGreaterEqual(values['host_thread_s'], 0)
            self.assertEqual(report['bad_lines'], 0)

    def test_reported_runnable_wait_is_a_delta_in_seconds(self):
        for end, expected in [(91_000_000, 0.025), (66_000_000, 0.0)]:
            with self.subTest(end=end):
                # The two samples include earlier queue time and a slice count.
                with patch('builtins.open', side_effect=[mock_open(read_data=b'980 66000000 8\n')(),
                                                        mock_open(read_data=f'1880 {end} 9\n'.encode())()]):
                    with probes.host_timing() as reading:
                        pass
                self.assertEqual(reading['host_runnable_s'], expected)

    def test_unavailable_or_inconsistent_counters_leave_other_clocks_intact(self):
        valid = b'100 25 1\n'
        for first, last in [(PermissionError(), valid), (valid, FileNotFoundError()),
                            (valid, b'broken'), (b'0 0 0', valid), (valid, b'110 16 2'),
                            (valid, b'90 30 2'), (b'20 -1 1', valid)]:
            with self.subTest(first=first, last=last):
                samples = [mock_open(read_data=b)() if isinstance(b, bytes) else b for b in (first, last)]
                with patch('builtins.open', side_effect=samples):
                    with probes.host_timing() as reading:
                        pass
                self.assertIsNone(reading['host_runnable_s'])
                self.assertGreaterEqual(reading['host_thread_s'], 0)
                self.assertGreaterEqual(reading['host_elapsed_s'], 0)

    def test_failed_update_does_not_publish_a_complete_measurement(self):
        with self.assertRaisesRegex(RuntimeError, 'update failed'):
            with probes.host_timing() as reading:
                raise RuntimeError('update failed')
        self.assertEqual(reading, {})

    def test_changed_thread_cannot_report_another_threads_cpu_time(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as worker:
            timer = probes.host_timing()
            reading = timer.__enter__()
            with self.assertRaisesRegex(ValueError, 'same thread'):
                worker.submit(timer.__exit__, None, None, None).result()
            self.assertEqual(reading, {})
