import hashlib
import json
import random
import unittest

import score


class Grading(unittest.TestCase):
    def setUp(self):
        self.key = score.labels()
        self.items = [dict(item=i, style=s, prompt=i+s) for i in self.key for s in score.STYLES]
        self.rows = []
        for model, seed in score.MODELS.items():
            order = self.items.copy()
            random.Random(seed).shuffle(order)
            for p in order:
                self.rows.append(dict(model=model, style=p['style'], item=p['item'],
                                      prompt_sha256=hashlib.sha256(p['prompt'].encode()).hexdigest(),
                                      elapsed_seconds=1, usage=dict(prompt_tokens=100, completion_tokens=5),
                                      answer=json.dumps(self.key[p['item']]), finish='stop'))

    def row(self, style, item='commands'):
        return next(r for r in self.rows if r['style'] == style and r['item'] == item)

    def summary(self):
        return score.compare(score.index(self.items, self.rows))

    def test_exact_type_and_format(self):
        expected = self.key['commands']
        bad = [dict(expected, shared=0), dict(expected, families=64.0), dict(expected, pairs=64),
               dict(expected, other=True), {}, dict(expected, mass_violation='no')]
        for value in bad:
            self.assertTrue(score.errors(dict(answer=json.dumps(value), finish='stop'), expected))
        answer = json.dumps(expected)
        for text in ('```json\n'+answer+'\n```', answer[:-1]+',"shared":false}', 'null', answer+' Extra'):
            self.assertTrue(score.errors(dict(answer=text, finish='stop'), expected))
        self.assertTrue(score.errors(dict(answer=answer, finish='length'), expected))
        self.assertFalse(score.errors(dict(answer=answer, finish='stop'), expected))

    def test_new_errors_and_expensive_answers_cannot_pass_on_more_correct_answers(self):
        self.assertFalse(self.summary()['eligible'])
        for item in ('projection', 'sink'):
            self.row('margins', item)['answer'] = '{}'
        self.assertTrue(self.summary()['eligible'])
        self.row('checks')['usage']['prompt_tokens'] = 401
        self.assertFalse(self.summary()['eligible'])
        self.row('checks')['usage']['prompt_tokens'] = 400
        self.assertTrue(self.summary()['eligible'])
        self.row('checks', 'higher')['answer'] = json.dumps(dict(self.key['higher'], joint='met'))
        result = self.summary()
        self.assertTrue(result['criteria']['more_exact'])
        self.assertFalse(result['criteria']['protected_fields'])
        self.assertFalse(result['eligible'])

    def test_a_new_failure_on_real_evidence_or_missing_usage_prevents_adoption(self):
        for item in ('higher', 'missing'):
            self.row('margins', item)['answer'] = '{}'
        self.row('checks')['answer'] = json.dumps(dict(self.key['commands'], pairs=64))
        self.assertFalse(self.summary()['criteria']['real_examples'])
        self.row('checks')['answer'] = json.dumps(self.key['commands'])
        self.row('margins')['error'] = 'TimeoutError'
        self.row('margins').pop('usage')
        self.assertFalse(self.summary()['eligible'])
        self.assertEqual(self.summary()['totals']['margins']['errors']['incomplete'], 1)

    def test_missing_duplicate_reordered_and_substituted_observations(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1], self.rows[::-1],
                     [dict(self.rows[0], prompt_sha256='a'*64), *self.rows[1:]]):
            with self.assertRaises(ValueError):
                score.index(self.items, rows)


if __name__ == '__main__':
    unittest.main()
