from pathlib import Path
import tempfile
import unittest

from measure import activity, phases, recipient_score, score, summarize
from recipient_launch import locate


class TrialTest(unittest.TestCase):
    def setUp(self):
        self.review = dict(baseline=True, second=True, author=True, recipient=True,
                           author_waits=[[2, 13], [10, 20]], recipient_waits=[])
        self.author = dict(marks=dict(baseline=8, second=15, diagnosis=20, recovery=22, finish=30))
        self.peer = dict(marks=dict(explain=10, replay=20, finish=40))

    def test_reviewed_idle_union_clipped_to_window(self):
        self.assertEqual(activity(10, 25, [[4, 15], [13, 20], [24, 80], [81, 83]]), 4)
        self.assertEqual(score(self.author, self.peer, self.review),
                         dict(baseline=8, second=15, active=50, complete=True))

    def test_missing_or_late_evidence_costs_budget(self):
        del self.author['marks']['second']
        self.assertEqual(score(self.author, None, self.review),
                         dict(baseline=8, second=900, active=1500, complete=False))
        self.author['marks']['second'] = 18
        self.peer['marks']['finish'] = 601
        self.assertEqual(score(self.author, self.peer, self.review)['active'], 610)
        self.review['baseline'] = False
        self.assertEqual(score(self.author, self.peer, self.review)['baseline'], 900)

    def test_do_not_drop_failures(self):
        rows = [score(self.author, self.peer, self.review) for _ in range(3)]
        rows[0] = score(self.author, None, self.review)
        self.assertEqual(summarize(rows)['active'], [50, 50, 610])
        self.assertEqual(summarize(rows)['completed'], 2)
        with self.assertRaises(ValueError):
            summarize(rows[:2])

    def test_recipient_repeat_counts_waits_only_once_and_charges_incomplete_trials(self):
        self.review['recipient_waits'] = [[0, 3], [2, 5], [18, 20]]
        success = recipient_score(self.peer, self.review)
        self.assertEqual(success, dict(replay=20, active=33, complete=True))
        for missing in ['explain', 'replay', 'finish']:
            marks = dict(self.peer['marks'])
            del marks[missing]
            failed = recipient_score(dict(marks=marks), self.review)
            self.assertEqual(failed, dict(replay=600, active=600, complete=False))
        self.assertEqual(summarize([failed, success, success], recipient_only=True),
                         dict(completed=2, attempts=3, replay=[20, 20, 600], active=[33, 33, 600]))

    def test_handoff_windows_split_attended_and_elapsed_time_at_marks(self):
        self.review['author_waits'].append([18, 24])
        self.review['recipient_waits'] = [[4, 12], [19, 22], [21, 27]]
        parts = phases(self.author, self.peer, self.review)
        self.assertEqual(parts['handoff'], dict(elapsed=8, active=6))
        self.assertEqual(parts['reproduction'], dict(elapsed=10, active=7))
        self.assertEqual(parts['extension'], dict(elapsed=20, active=13))
        self.assertEqual(sum(p['active'] for p in parts.values()),
                         score(self.author, self.peer, self.review)['active'])
        self.assertIsNone(phases(self.author, None, self.review))

    def test_reviewed_launch_excludes_help_and_clips_waits(self):
        with tempfile.TemporaryDirectory() as root:
            peer = Path(root) / 'pl1h'
            peer.mkdir()
            (peer / 'setup').write_text('10\n12\n')
            (peer / 'marks').write_text('start 100\nexplain 105\nbaseline 125\nreplay 135\n')
            (peer / 'calls').write_text('102 build\n106 build\n110 build\n130 resume\n')
            (peer / 'compute').write_text('baseline 12 8 1 600 0\n')
            review = dict(recipient_waits=[[8, 13], [22, 26]])
            self.assertEqual(locate(peer, review), dict(before_launch=3, through_baseline=9,
                                                       after_baseline=9, command_wall=12))
            (peer / 'compute').write_text('baseline 21 8 1 600 0\n')
            with self.assertRaisesRegex(ValueError, 'reviewed launch'):
                locate(peer, review)
