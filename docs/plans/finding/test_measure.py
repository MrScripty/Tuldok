import unittest

from measure import activity, score, summarize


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
