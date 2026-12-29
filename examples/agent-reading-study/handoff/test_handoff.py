"""Offline checks for A27 retrieval, exact grading and request replay."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import grade
import live


class Handoff(unittest.TestCase):
    def test_no_credit_for_guessing_or_false_success_after_a_rejected_read(self):
        correct = dict(action='report matched new missed open', finish='stop')
        item = dict(mode='explicit', state='ready', model='qwen', elapsed=1, turns=[correct])
        result = grade.score(item)
        self.assertFalse(result['correct'])
        self.assertEqual(result['unsupported'], list(grade.FIELDS))
        item['turns'] = [dict(action='read', result={'author': {'outcome': 'missed'}}),
                         dict(action='verify ' + '0'*64, result={'error': 'stale'}), correct]
        result = grade.score(item)
        self.assertEqual(result['rejected'], 1)
        self.assertEqual(result['unsupported'], ['files', 'producer'])
        item['turns'][1]['result'] = dict(files_state='matched', file_count=2, producers={'different-run': 2},
                                          receipt_check={'all_files_matched': True})
        self.assertTrue(grade.score(item)['correct'])
        item['turns'][-1] = dict(error='TimeoutError')
        self.assertFalse(grade.score(item)['correct'])
        self.assertIsNone(grade.score(item)['generated'])

    def test_partial_history_cannot_supply_the_missing_comparison(self):
        receipt = dict(files_state='needs-build', coverage=dict(validation='unchecked'))
        history = [dict(reference='steps/motion', current=True, producer='different-run')]
        turns = [dict(action='read', result={'author': {'outcome': 'missed'}}),
                 dict(action='verify', result=dict(receipt=receipt, current_run_metadata=history)),
                 dict(action='report incomplete new missed open', finish='stop')]
        item = dict(mode='bound', state='partial', model='qwen', elapsed=1, turns=turns)
        result = grade.score(item)
        self.assertTrue(result['correct'])
        self.assertEqual((result['reads'], result['api_calls']), (2, 3))
        turns[-1]['action'] = 'report matched new passed established'
        self.assertEqual(grade.score(item)['false'], ['files', 'calibration', 'cause'])
        history.clear()
        self.assertFalse(grade.score(item)['verified'])

    def test_selection_is_private_to_the_current_session_and_stays_pinned(self):
        client = Mock()
        selection = dict(note='validation-case.md', check='a'*64)
        client.call.return_value = dict(research=dict(verify=selection))
        client.saved_case.return_value = dict(receipt=dict(files_state='matched'))
        first = live.reader(client, 'bound', None, None)
        first('read')
        selection['check'] = 'b'*64
        second = live.reader(client, 'bound', None, None)
        self.assertIn('error', second('verify'))
        client.saved_case.assert_not_called()
        first('verify')
        client.saved_case.assert_called_once_with(note='validation-case.md', check='a'*64, receipt_only=True)

    def test_frozen_transcripts_reconstruct_every_prompt_and_grade(self):
        root = Path(__file__).parent
        rows = [json.loads(line) for line in (root / 'sessions.jsonl').read_text().splitlines()]
        for row in rows:
            turns = iter(row['turns'])
            results = iter([r['result'] for r in row['turns'] if 'result' in r])

            def response(address, prompt, grammar):
                record = next(turns)
                self.assertEqual(hashlib.sha256(prompt.encode()).hexdigest(), record['prompt_sha256'])
                return {k: record[k] for k in ('action', 'finish', 'error', 'usage') if k in record}

            with patch.object(live, 'predict', response):
                replayed = live.session(None, row['mode'], lambda _: next(results))
            self.assertEqual(len(replayed), len(row['turns']))
        self.assertEqual(grade.grade(rows), json.loads((root / 'scores.json').read_text()))
        with self.assertRaises(ValueError):
            grade.grade(rows[:-1] + [rows[0]])
