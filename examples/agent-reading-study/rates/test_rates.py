"""Check grading independently of either model's answers."""
import hashlib
import json
import random
import unittest

import prepare
import score


class Reading(unittest.TestCase):
    def setUp(self):
        self.key = json.loads((score.HERE/'key.json').read_bytes())

    def examples(self):
        rows = []
        for name, seed in score.MODELS.items():
            items = list(prepare.prompts())
            random.Random(seed).shuffle(items)
            for row in items:
                rows.append(dict(item=row['item'], style=row['style'], model=name,
                                 prompt_sha256=hashlib.sha256(row['prompt'].encode()).hexdigest(),
                                 answer=json.dumps(self.key[row['item']]), finish='stop',
                                 usage=dict(prompt_tokens=100, completion_tokens=30), elapsed_seconds=1.0))
        return rows

    def test_frozen_labels_match_checks_and_ordered_session_data(self):
        for name, data in prepare.cases():
            target = self.key[name]
            tests = prepare.checks(data)
            labels = ['unknown' if v is None else 'yes' if v else 'no' for v in tests.values()]
            self.assertEqual(labels, [target[k] for k in ('efficient', 'consistent', 'faster', 'earlier')])
            self.assertEqual(sum(v is not None for v in data['tuldok']), target['measured'])
            self.assertEqual(data['below_target'], target['misses'])

    def test_corrupted_prompt_duplicate_and_incomplete_logs(self):
        rows = self.examples()
        for trial in [rows[:-1], rows + rows[:1], rows[::-1], [dict(rows[0], prompt_sha256='0'*64), *rows[1:]]]:
            self.assertRaises(ValueError, score.score, trial)

    def test_valid_syntax_and_exact_types_required(self):
        key = self.key['plume']
        for bad in [dict(key, measured=3.0), dict(key, extra=1), dict(key, misses=[2.0])]:
            self.assertTrue(score.wrong(dict(finish='stop', answer=json.dumps(bad)), key))
        for text in ['{"x":0,"x":1}', '```json\n'+json.dumps(key)+'\n```']:
            self.assertIn('invalid_json', score.wrong(dict(finish='stop', answer=text), key))

    def test_gains_regressions_and_timeouts(self):
        rows = self.examples()
        self.assertFalse(score.score(rows)['passed'])
        target = next(r for r in rows if r['item']=='image' and r['style']=='summary')
        target['answer'] = json.dumps(dict(self.key['image'], faster='no'))
        self.assertTrue(score.score(rows)['passed'])
        other = next(r for r in rows if r['item']=='missing' and r['style']=='checks')
        del other['usage']
        other['error'] = 'TimeoutError'
        stats = score.score(rows)
        self.assertFalse(stats['criteria']['no_new_errors'])
        self.assertFalse(stats['criteria']['budget'])
        self.assertIsNone(stats['checks']['prompt'])
        self.assertEqual(stats['checks']['errors']['incomplete'], 1)


if __name__ == '__main__':
    unittest.main()
