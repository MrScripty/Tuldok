"""Exercise the restart clock and order checks without training."""
import unittest

from scripts import benchmark_decoder_restore as benchmark


class RestoreTimings(unittest.TestCase):
    def setUp(self):
        # The deliberately slow warmup must be excluded from both endpoints.
        self.rows = []
        for block, order in enumerate(benchmark.ORDERS):
            for mode in order:
                seconds = 1000 if not block else {'direct': 7, 'sequential': 4, 'overlap': block}[mode]
                self.rows.append(dict(block=block, mode=mode, restored=seconds, first=seconds+1, past=seconds+3))

    def test_compares_the_two_clocks_against_their_declared_controls(self):
        result = benchmark.summarize(self.rows)
        self.assertEqual(result['seconds']['overlap'], dict(restored=3.5, first=4.5, past=6.5))
        self.assertEqual(result['restore_ratio'], 3.5/4)
        self.assertEqual(result['progress_ratio'], 6.5/10)

    def test_missing_or_misordered_launch_prevents_summary(self):
        for rows in (self.rows[1:], self.rows[:-1], self.rows[::-1], self.rows+self.rows[-1:]):
            with self.assertRaisesRegex(ValueError, 'Missing or reordered'):
                benchmark.summarize(rows)
