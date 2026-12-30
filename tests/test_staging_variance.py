"""A timing block consists of six complete counterbalanced pairs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import benchmark_staging_variance as experiment, report_staging_variance as report


class StagingVariance(unittest.TestCase):
    def setUp(self):
        self.data = dict(header={'before': 'a', 'after': 'b'}, blocks=[])
        for number, cores, same in experiment.schedule():
            # AB has a 2x slowdown and BA a 4x slowdown. Move both across rounds.
            x = number if not same else 1
            times = [1, 2*x, 4*x, 1] * 3 if not same else [1] * 12
            self.data['blocks'].append(dict(round=number, cores=cores, same=same, wall=times))

    def test_time_blocks_keep_order_and_half_differences(self):
        results = report.summarize(self.data)
        for cpu in (1, 2):
            records = [r for r in self.data['blocks'] if r['cores'] == cpu]
            self.assertEqual(len(records), 60)
            self.assertEqual(sum(r['same'] for r in records[::2]), 15)
            self.assertEqual(results[f'{cpu}-control']['interval'], [1, 1])
            self.assertEqual(results[f'{cpu}-candidate'],
                             dict(ratio=46.5, interval=[30, 63], difference_us=45_500_000,
                                  above_limit=30, halves=[24, 69], orders=[31, 62]))

    def test_partial_round_changed_affinity_and_invalid_measurement_are_refused(self):
        row = self.data['blocks'][-1]
        for change in (dict(cores=3), dict(wall=[1] * 11), dict(wall=[float('inf')] * 12), dict(wall=[-1] * 12)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                report.summarize(dict(self.data, blocks=self.data['blocks'][:-1] + [dict(row, **change)]))
        self.data['blocks'].pop()
        with self.assertRaises(ValueError):
            report.summarize(self.data)

    def test_swapped_worker_results_do_not_invert_a_pair(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'workers'
            trials = [dict(pair=i, engine=e, wall=1) for i in range(1, 7) for e in ('before', 'after')]
            path.write_text('{}\n{}\n' + json.dumps(dict(trials=trials)))
            with self.assertRaisesRegex(ValueError, 'order'):
                report.compact(path)
