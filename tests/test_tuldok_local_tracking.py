"""Check the comparison contract without an MLflow or PostgreSQL installation."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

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

    def test_ambiguous_missing_or_incomplete_tracking_records_stop_before_download(self):
        def run(arm, state='FINISHED'):
            row = Mock()
            row.data.tags = dict(subject=arm)
            row.info.status = state
            return row

        for runs in ([run('a')], [run('a'), run('a')], [run('a'), run('b'), run('a')],
                     [run('a'), run('b', 'RUNNING')]):
            client = Mock()
            client.search_runs.return_value = runs
            with self.assertRaises(ValueError):
                list(bench.tracked(client, '1', '17', self.task))
            client.download_artifacts.assert_not_called()

    def test_three_distinct_engines_and_all_queries_required(self):
        rows = [dict(reader=engine, first=2, warm=[0.1] * 6)
                for i in range(3) for engine in bench.READERS[i:] + bench.READERS[:i]]
        self.assertFalse(bench.summary(rows)['warm']['win'])
        for change in (dict(reader='mlflow'), dict(first=float('nan')), dict(warm=[1]),
                       dict(warm=[0.1] * 5 + [0])):
            with self.assertRaises(ValueError):
                bench.summary([rows[0] | change, *rows[1:]])

    def test_published_timings_and_independent_case_counts(self):
        path = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research/b10-tracking.json'
        studies = bench.read(path)['studies']
        self.assertEqual(set(studies), set(bench.STUDIES))
        for name, study in studies.items():
            self.assertEqual(bench.summary(study['trials']), study['summary'])
            self.assertEqual(set(study['cases']), set(bench.SEEDS))
            ids = set()
            for pair in study['cases'].values():
                self.assertEqual(pair['count'], bench.STUDIES[name][1])
                self.assertEqual(pair['worst'] is None, pair['worse'] == 0)
                if pair['worst']:
                    _, a, b, delta = pair['worst']
                    self.assertEqual(delta, b - a)
                    self.assertGreater(delta, 0)
                self.assertRegex(pair['digest'], r'^[0-9a-f]{64}$')
                for fit, evaluation in pair['producers']:
                    ids.update([fit, evaluation])
            self.assertEqual(len(ids), 8)
