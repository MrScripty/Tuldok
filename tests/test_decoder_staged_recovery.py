"""Check the staging-inclusive decoder comparison without a training stack."""
from itertools import permutations
from pathlib import Path
import unittest

from scripts import benchmark_decoder_staging as staged


class StagedRecovery(unittest.TestCase):
    def test_methods_occupy_each_position_once_and_balance_neighbors(self):
        launches = list(staged.launches())
        self.assertEqual(len(launches), 42)
        self.assertEqual(launches[:6], [(0, name) for name in staged.METHODS])
        groups = [[name for block, name in launches if block == i] for i in range(1, 7)]
        for row in (*groups, *zip(*groups)):
            self.assertCountEqual(row, staged.METHODS)
        self.assertCountEqual([(a, b) for row in groups for a, b in zip(row, row[1:])],
                              permutations(staged.METHODS, 2))

    def test_medians_include_the_copy_in_the_launch_it_belongs_to(self):
        # One long copy accompanies the fastest trainer. Adding the two medians would give 13.5.
        rows = []
        for block, name in staged.launches():
            stage = 0
            duration = 100
            if block:
                duration = dict(pytorch=12, pytorch_empty=11, accelerate=13, accelerate_empty=10,
                                managed=15, managed_empty=block+10)[name]
                if name.startswith('managed'):
                    stage = 9 if block == 1 else 0
            clocks = {k: duration+i-3 for i, k in enumerate(staged.CLOCKS)}
            rows.append(dict(block=block, name=name, stage=stage, clocks=clocks))
        result = staged.summarize(rows)
        self.assertEqual(result['fastest_control'], 'accelerate_empty')
        self.assertEqual(result['internal_ratio'], 14.5/15)
        self.assertEqual(result['competitive_ratio'], 14.5/10)
        self.assertEqual(result['seconds']['managed_empty']['trainer']['progress'], 13.5)
        for bad in (rows[1:], rows[:-1], rows[::-1], rows + rows[-1:]):
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                staged.summarize(bad)

    def test_measured_recoveries_match_the_reference(self):
        base = staged.base
        report = base.read(staged.REFERENCE.with_name('b64-results.json'))
        control = base.read(staged.REFERENCE)
        for key in ('sources', 'trace', 'cores'):
            self.assertEqual(report[key], control[key])
        self.assertEqual(report['harness'], base.file_digest(Path(staged.__file__)))
        self.assertEqual(report['summary'], staged.summarize(report['trials']))
        for key, step in [('initial', 24), ('final', 27)]:
            self.assertEqual(set(report[key]), {'key', 'step', 'model', 'rng', 'scheduler', 'optimizer'})
            self.assertEqual(report[key]['step'], base.digest(step))
        self.assertEqual(report['initial']['key'], report['final']['key'])
        for row in report['trials']:
            self.assertTrue(0 < row['peak_kib'] <= 3*1024**2)
            if row['name'].startswith('managed'):
                self.assertGreater(row['stage'], 0)
            else:
                self.assertEqual(row['stage'], 0)
            times = [row['clocks'][k] for k in staged.CLOCKS]
            self.assertTrue(all(a < b for a, b in zip([0] + times, times)))
