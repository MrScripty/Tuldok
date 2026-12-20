"""Bounded arrays share only an invocation's immutable inputs, never report authority."""
import contextlib
from dataclasses import replace
import io
import json
from pathlib import Path
from unittest import mock
import unittest

import test_tuldok_project_saved_comparison as fixture
from tuldok_project import saved_comparison, snapshot, results, v1
from tuldok_project.__main__ import main


class SharedBatchTests(unittest.TestCase):
    setUp = fixture.SavedComparisonTests.setUp
    git = fixture.SavedComparisonTests.git
    write = fixture.SavedComparisonTests.write
    commit = fixture.SavedComparisonTests.commit
    definition = fixture.SavedComparisonTests.definition
    benchmark = fixture.SavedComparisonTests.benchmark
    row = staticmethod(fixture.SavedComparisonTests.row)

    def prepare(self):
        for name, value in [('short', 4.0), ('long', 2.0)]:
            doc = self.definition(name)
            doc['metrics'] += [{'id': 'error', 'title': 'Error', 'units': 'fraction', 'better': 'lower'},
                               {'id': 'score', 'title': 'Score', 'units': 'points', 'better': 'higher'}]
            self.write(f'benchmarks/{name}.json', doc)
            self.write(f'results/{name}.csv', results.write_results([
                self.row(value), replace(self.row(value + 10), metric='error', count=32),
                replace(self.row(value + 20), metric='score', count=10, unavailable=2)]))
        self.revision = self.commit()

    def args(self):
        return dict(revision=self.revision, baseline_benchmark='short', baseline_subject='fit',
                    candidate_benchmark='long', candidate_subject='fit')

    def batch(self, metrics=('score', 'cost', 'error')):
        return saved_comparison.compare_many(self.project, **self.args(), metrics=metrics)

    def cli(self, *flags):
        argv = ['compare-saved-evidence', str(self.project), '--revision', self.revision,
                '--baseline-benchmark', 'short', '--baseline-subject', 'fit',
                '--candidate-benchmark', 'long', '--candidate-subject', 'fit', *flags]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = main(argv)
        return status, out.getvalue(), err.getvalue()

    def test_ordered_exact_single_reports_share_reads_and_validation_only(self):
        self.prepare()
        order = ['score', 'cost', 'error']
        expected = [saved_comparison.compare(self.project, **self.args(), metric=m) for m in order]
        with mock.patch.object(snapshot, '_file_entries', wraps=snapshot._file_entries) as read, \
                mock.patch.object(saved_comparison, '_document', wraps=saved_comparison._document) as parse, \
                mock.patch.object(results, 'check_results', wraps=results.check_results) as validate:
            answer = self.batch(order)
        self.assertEqual(saved_comparison._exact_value(answer), saved_comparison._exact_value(expected))
        self.assertEqual(read.call_count, 2)  # five core documents, then the two selected recipes
        self.assertEqual(parse.call_count, 5)
        self.assertEqual(validate.call_count, 2)
        self.assertEqual(answer[0]['candidate']['summary']['count'], 10)
        self.assertEqual(answer[0]['candidate']['summary']['unavailable'], 2)
        self.assertEqual(answer[2]['baseline']['metric']['units'], 'fraction')
        self.assertEqual(answer[0]['pairing']['state'], 'unavailable')
        # Shared parsing is internal, not mutable aliases returned to a caller.
        before = json.loads(json.dumps(answer[1]))
        answer[0]['manifest']['blob'] = 'changed'
        answer[0]['baseline']['evidence']['recipe']['path'] = 'changed'
        answer[0]['factors']['actual_cases']['state'] = 'changed'
        self.assertEqual(answer[1], before)
        self.assertEqual(self.batch(order), expected)

    def test_metric_request_is_bounded_unique_and_explicit(self):
        for metrics in (None, 'cost', [], ['cost'] * 2, ['bad name'], [True], ['m' + str(i) for i in range(17)]):
            with self.subTest(metrics=metrics), mock.patch.object(snapshot, 'ProjectDocuments') as git:
                with self.assertRaises(snapshot.SnapshotError) as error:
                    self.batch(metrics)
                self.assertEqual(error.exception.code, 'invalid')
                git.assert_not_called()
        self.assertEqual(self.batch(['cost']), [saved_comparison.compare(self.project, **self.args(), metric='cost')])

    def test_later_failure_is_atomic_and_matches_single_refusal(self):
        self.prepare()
        for metrics in (['cost', 'absent'], ['absent', 'cost']):
            with self.assertRaises(snapshot.SnapshotError) as error:
                self.batch(metrics)
            with self.assertRaises(snapshot.SnapshotError) as single:
                saved_comparison.compare(self.project, **self.args(), metric='absent')
            self.assertEqual((error.exception.code, str(error.exception)),
                             (single.exception.code, str(single.exception)))
            status, out, _ = self.cli('--metrics', *metrics, '--json')
            self.assertEqual(status, 1)
            self.assertEqual(json.loads(out), {'error': {'code': 'not-found',
                                                      'next_action': 'check-selection-and-committed-evidence'}})
        with self.assertRaises(v1.Error) as error:
            v1.compare_saved_evidence_many(self.project, **self.args(), metrics=['cost', 'absent'])
        self.assertEqual(error.exception.code, 'not-found')

    def test_cli_compact_and_public_api_preserve_values_and_saved_single(self):
        self.prepare()
        normal = self.cli('--metrics', 'score', 'cost', '--json')
        compact = self.cli('--metrics', 'score', 'cost', '--json', '--compact')
        self.assertEqual(normal[0], 0)
        self.assertEqual(compact[0], 0)
        self.assertEqual(json.loads(normal[1]), json.loads(compact[1]))
        self.assertLess(len(compact[1]), len(normal[1]))
        self.assertEqual(json.loads(compact[1]), v1.compare_saved_evidence_many(
            self.project, **self.args(), metrics=['score', 'cost']))
        self.assertEqual(json.loads(self.cli('--metric', 'cost', '--compact')[1]),
                         json.loads(self.cli('--metric', 'cost')[1]))
        path = self.repository / 'saved.json'
        status, output, _ = self.cli('--metric', 'cost', '--save-review', str(path), '--compact')
        self.assertEqual(status, 0)
        self.assertEqual(saved_comparison.check_review(self.project, path), json.loads(output))
        forbidden = self.repository / 'batch.json'
        status, output, _ = self.cli('--metrics', 'cost', 'score', '--save-review', str(forbidden))
        self.assertEqual(status, 2)
        self.assertEqual(output, '')
        self.assertFalse(forbidden.exists())
        descriptor = v1.capabilities()['offline_evidence']['compare_saved_evidence_many']
        self.assertTrue(descriptor['atomic'])
        self.assertEqual(descriptor['arguments']['properties']['metrics']['maxItems'], 16)

    def test_sixteen_metrics_supported_with_unchanged_metric_specific_data(self):
        metrics = ['cost', *['extra_' + str(i) for i in range(15)]]
        for name, value in [('short', 4.0), ('long', 2.0)]:
            doc = self.definition(name)
            doc['metrics'] += [{'id': m, 'title': m, 'units': 'ms', 'better': 'lower'} for m in metrics[1:]]
            self.write(f'benchmarks/{name}.json', doc)
            self.write(f'results/{name}.csv', results.write_results([
                replace(self.row(value + i), metric=m) for i, m in enumerate(metrics)]))
        self.revision = self.commit()
        report = self.batch(metrics)
        self.assertEqual(len(report), 16)
        self.assertEqual([r['metric'] for r in report], metrics)
        self.assertEqual(report[-1]['candidate']['summary']['statistics']['mean'], 17.0)
        self.assertEqual(report[-1], saved_comparison.compare(self.project, **self.args(), metric=metrics[-1]))

    def test_early_selection_failure_precedes_recipe_validation(self):
        self.prepare()
        self.write('recipes/long.json', '{broken')
        self.revision = self.commit()
        for metrics, expected in ((['absent', 'cost'], 'not-found'), (['cost', 'absent'], 'invalid')):
            with self.subTest(metrics=metrics), self.assertRaises(snapshot.SnapshotError) as error:
                self.batch(metrics)
            self.assertEqual(error.exception.code, expected)
        (self.project / 'recipes/long.json').unlink()
        self.revision = self.commit()
        answer = self.batch(['cost', 'score'])
        for item in answer:
            self.assertIsNone(item['candidate']['evidence']['recipe'])
            self.assertEqual(item['factors']['declared_training_inputs']['state'], 'unknown')
            self.assertEqual(item['factors']['declared_training_settings']['state'], 'unknown')

    def test_no_cache_crosses_calls_or_masks_changed_evidence(self):
        self.prepare()
        first = self.batch()
        self.write('results/short.csv', 'dirty ignored worktree')
        self.assertEqual(self.batch(), first)
        self.revision = self.commit()
        with self.assertRaises(snapshot.SnapshotError) as error:
            self.batch()
        self.assertEqual(error.exception.code, 'invalid')
        # A valid first metric must not hide a broken summary in the same committed table.
        self.write('results/short.csv', results.write_results([self.row(4), self.row(4)]))
        self.revision = self.commit()
        with self.assertRaises(snapshot.SnapshotError) as error:
            self.batch(['cost'])
        self.assertEqual(error.exception.code, 'invalid')


if __name__ == '__main__':
    unittest.main()
