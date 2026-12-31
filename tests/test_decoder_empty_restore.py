"""Verify the four-method restart comparison without a training environment."""
from itertools import permutations
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

from scripts import benchmark_research as base

PLAN = Path(__file__).resolve().parents[1]/'docs/plans/single-computer-ai-research'
SCRIPT = PLAN/'b63_replay.py'
with patch.object(sys, 'path', sys.path.copy()):
    replay = runpy.run_path(str(SCRIPT))


class DecoderAllocation(unittest.TestCase):
    def test_balances_launch_position_and_previous_method(self):
        modes = replay['MODES']
        launches = list(replay['launches']())
        self.assertEqual(launches[:4], [(0, mode) for mode in modes])
        rounds = [[m for b, m in launches if b == block] for block in range(1, 5)]
        for group in (*rounds, *zip(*rounds)):
            self.assertCountEqual(group, modes)
        pairs = [pair for group in rounds for pair in zip(group, group[1:])]
        self.assertCountEqual(pairs, permutations(modes, 2))

    def test_excludes_warmup_and_selects_faster_direct_median(self):
        for direct, empty in [(5, 9), (9, 5)]:
            times = dict(managed=6, managed_empty=3, direct=direct, direct_empty=empty)
            rows = []
            for block, mode in replay['launches']():
                time = times[mode] + block if block else 1000
                rows.append(dict(block=block, mode=mode, restored=time, first=time+1, past=time+3))
            result = replay['summarize'](rows)
            self.assertEqual(result['restore_ratio'], 5.5/8.5)
            self.assertEqual(result['progress_ratio'], 8.5/10.5)
            for invalid in (rows[1:], rows[::-1], rows + rows[-1:]):
                with self.assertRaisesRegex(ValueError, 'Incomplete'):
                    replay['summarize'](invalid)

    def test_retained_run_matches_uninterrupted_reference(self):
        result = base.read(PLAN/'b63-starts.json')
        previous = base.read(PLAN/'b48-starts.json')
        for key in ('sources', 'control', 'trace', 'cores', 'python'):
            self.assertEqual(result[key], previous[key])
        self.assertEqual(result['harness'], base.file_digest(SCRIPT))
        self.assertEqual(result['summary'], replay['summarize'](result['trials']))
        self.assertEqual(set(result['state']), {'model', 'optimizer', 'scheduler', 'rng', 'step', 'key'})
        self.assertEqual(result['state']['step'], base.digest(27))
        for row in result['trials']:
            self.assertTrue(0 < row['peak_kib'] <= 3*1024**2)
            self.assertTrue(0 < row['restored'] < row['first'] < row['past'])

    def test_quiet_repeat_matches_the_first_series_and_admits_every_launch(self):
        first = base.read(PLAN/'b63-starts.json')
        quiet = base.read(PLAN/'b63-quiet.json')
        self.assertEqual(quiet, dict(first, trials=quiet['trials'], summary=replay['summarize'](quiet['trials'])))
        for row in quiet['trials']:
            for key in ('cpu', 'io'):
                self.assertTrue(0 <= row['pressure'][key]['avg10'] < 1)
            self.assertTrue(0 < row['peak_kib'] <= 3*1024**2)
            self.assertTrue(0 < row['restored'] < row['first'] < row['past'])
