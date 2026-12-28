"""Check the comparison contract without an MLflow or PostgreSQL installation."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts import benchmark_local_tracking as bench


def panel(name, values):
    return json.dumps(dict(benchmark='check', subject=name, values=[
        dict(case=case, metric='loss', value=value) for case, value in values
    ])).encode()


class Comparison(unittest.TestCase):
    def setUp(self):
        self.task = dict(benchmark='benchmarks/check', metric='loss', count=3, arms=['a', 'b'])
        self.a = panel('a', [('x', 9), ('z', 1), ('y', 0)])
        self.b = panel('b', [('y', 1), ('x', 7), ('z', 2)])

    def test_pair_by_case_and_rank_by_loss_increase_then_case(self):
        self.assertEqual(bench.rank(self.task, [self.a, self.b]),
                         [['y', 0, 1, 1], ['z', 1, 2, 1], ['x', 9, 7, -2]])

    def test_incorrect_or_missing_evidence_is_not_a_tie(self):
        for changed in ([('x', 1)], [('y', 1), ('y', 1), ('x', 7)],
                        [('x', 2), ('y', 1), ('other', 2)], [('x', 7), ('y', None), ('z', 2)],
                        [('x', 7), ('y', float('nan')), ('z', 2)], [('x', 7), ('y', True), ('z', 2)]):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                bench.rank(self.task, [self.a, panel('b', changed)])
        with self.assertRaises(ValueError):
            bench.rank(self.task, [self.b, self.a])

    def test_wrong_producer_or_changed_order_invalidates_a_timing(self):
        expected = dict(producers=[['f', 'e'], ['g', 'v']], rows=bench.rank(self.task, [self.a, self.b]))
        for wrong in (dict(producers=[['wrong', 'e'], ['g', 'v']]), dict(rows=expected['rows'][::-1])):
            with self.assertRaises(ValueError):
                bench.check_answer(expected, expected | wrong)

    def test_damaged_local_artifact_fails_before_parsing(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'results.json'
            path.write_bytes(self.a)
            digest = hashlib.sha256(self.a).hexdigest()
            self.assertEqual(bench.verified(path, digest), self.a)
            path.write_bytes(self.b)
            with self.assertRaises(ValueError):
                bench.verified(path, digest)
