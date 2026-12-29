import hashlib
import unittest

from score import collect, grade
from single import single


class GradeTest(unittest.TestCase):
    panel = dict(answers=['none', 'training', 'models'], available={'training': [], 'models': []})

    def test_erroneous_calls_are_distinct_from_refusals(self):
        self.assertEqual(grade(dict(answer='models none training', finish='stop'), self.panel),
                         ['unavailable', 'denied', 'wrong'])

    def test_grade_entire_reply_without_repair(self):
        for row in [dict(answer='none training', finish='stop'), dict(error='TimeoutError'),
                    dict(answer='none training models.', finish='stop'),
                    dict(answer='none training models', finish='length')]:
            self.assertEqual(grade(row, self.panel), ['invalid'] * 3)
        self.assertEqual(grade(dict(answer='none training models\n', finish='stop'), self.panel), ['correct'] * 3)

    def test_order_and_identity(self):
        inputs = [dict(prompt='test', item='i', style='a')]
        row = dict(item='i', style='a', prompt_sha256=hashlib.sha256(b'test').hexdigest(),
                   answer='none training models', finish='stop')
        pair = [dict(row, model=m) for m in ('qwen', 'gemma')]
        for rows in (pair[:1], pair[::-1], pair + pair, [dict(pair[0], prompt_sha256='bad'), pair[1]]):
            with self.assertRaises(ValueError):
                collect(inputs, iter(rows), {'i': self.panel})
        totals, _ = collect(inputs, iter(pair), {'i': self.panel})
        self.assertEqual(totals['qwen', 'a']['missing_usage'], 1)

    def test_truth_table(self):
        _, keys = single(compact=True)
        self.assertEqual({k: v['answers'][0] for k, v in keys.items()},
                         {'1-inspect': 'statistics', '1-limited': 'none', '2-inspect': 'none',
                          '2-editor': 'definitions', '6-inspect': 'none', '6-editor': 'training',
                          '3-inspect': 'evidence', '3-limited': 'none'})


if __name__ == '__main__':
    unittest.main()
