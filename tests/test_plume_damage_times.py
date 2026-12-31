"""Check the complete damaged-checkpoint comparison without loading any model files."""
import copy
import json
from statistics import median
import unittest

from scripts.plume_damage_times import ENGINES, PLAN, summarize


class DamagedRecovery(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in (PLAN / 'b68-times.jsonl').read_text().splitlines()]

    def test_reports_all_six_rounds_excluding_warmup(self):
        for i, row in enumerate(self.rows[:3]):
            row['times'][-1] += 100 + i
        report = summarize(self.rows)
        totals = {name: [r['times'][2] for r in self.rows[3:] if r['engine'] == name] for name in ENGINES}
        for name, times in totals.items():
            self.assertEqual(len(times), 6)
            self.assertEqual(report['medians'][name]['total'], median(times))
            self.assertEqual(report['ranges'][name], [min(times), max(times)])
            if name != 'tuldok':
                expected = median(totals['tuldok'][i] - times[i] for i in range(6))
                self.assertEqual(report['paired_difference'][name], expected)
        fastest = min(median(totals['accelerate']), median(totals['pytorch']))
        self.assertEqual(report['ratio'], median(totals['tuldok']) / fastest)

    def test_rejects_missing_or_reordered_launches(self):
        for invalid in (self.rows[1:], self.rows[:-1], self.rows[::-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                summarize(invalid)

    def test_checks_decision_and_control_for_warmup_and_trials(self):
        for index in (0, -1):
            row = self.rows[index]
            rejected, selected = row['review']
            for key, value in [('review', [selected]), ('review', [selected, rejected]),
                               ('review', [rejected, [600, 'verified', '0' * 64]]),
                               ('damaged', ''), ('resumed', ''), ('final', '')]:
                rows = copy.deepcopy(self.rows)
                rows[index][key] = value
                with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                    summarize(rows)

    def test_rejects_missing_or_unordered_progress(self):
        row = self.rows[1]
        for key, value in [('approved', False), ('ready', row['approved']), ('restored', float('nan')),
                           ('times', row['times'][:2]), ('times', row['times'][::-1]),
                           ('times', [*row['times'][:2], float('inf')])]:
            rows = copy.deepcopy(self.rows)
            rows[1][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                summarize(rows)
