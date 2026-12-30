"""The public record must support both clocks and the original recovery checks."""
import json
from statistics import median
import unittest

from scripts.plume_restart_times import PLAN, summarize


class PlumeRestartTimes(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in (PLAN / 'b67-times.jsonl').read_text().splitlines()]

    def test_pairs_by_round_and_omits_warmup(self):
        report = summarize(self.rows)
        for index, clock in enumerate(('wall', 'cpu')):
            times = {(r['round'], r['engine']): r['stamps']['first_new_update'][index] for r in self.rows}
            expected = median(times[i, 'tuldok'] - times[i, 'pytorch'] for i in range(1, 7))
            self.assertEqual(report[clock]['paired_difference']['pytorch'], expected)
            self.assertEqual(report[clock]['medians']['tuldok']['total'],
                             median(times[i, 'tuldok'] for i in range(1, 7)))

    def test_rejects_missing_and_reordered_observations(self):
        with self.assertRaisesRegex(ValueError, 'sequence'):
            summarize(self.rows[:-1])
        self.rows[3], self.rows[4] = self.rows[4], self.rows[3]
        with self.assertRaisesRegex(ValueError, 'sequence'):
            summarize(self.rows)

    def test_rejects_changed_control_even_in_warmup(self):
        self.rows[0]['comparison']['resumed'] = 'different'
        with self.assertRaisesRegex(ValueError, 'resumed'):
            summarize(self.rows)

    def test_rejects_invalid_measurements(self):
        stamps = self.rows[-1]['stamps']
        for pair in ([0, 1], [1], [1, float('nan')], [stamps['restore'][0], stamps['engine'][1]],
                     [sum((stamps['engine'][0], stamps['restore'][0])) / 2, stamps['restore'][1]]):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                stamps['restore'] = pair
                summarize(self.rows)
