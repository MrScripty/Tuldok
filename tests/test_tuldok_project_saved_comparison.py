"""Committed comparison inspection works in a normal Git checkout without a database."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from tuldok_project import results, saved_comparison, snapshot


class SavedComparisonTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.repository = Path(self.scratch.name)
        self.project = self.repository / 'nested' / 'study'
        self.project.mkdir(parents=True)
        self.git('init', '-q')
        self.write('tuldok.json', {'format': 'tuldok_project_v1', 'id': 'a' * 32, 'name': 'Comparison'})
        for name, horizon, value in (('short', 1, 4.0), ('long', 4, 2.0)):
            self.benchmark(name, horizon, value)
        self.revision = self.commit()

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repository),
                                        '-c', 'user.name=Tuldok Tests',
                                        '-c', 'user.email=tuldok-tests@example.invalid', *args],
                                       text=True).strip()

    def write(self, name, value):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value), encoding='utf-8')

    def commit(self):
        self.git('add', '--all')
        self.git('commit', '-qm', 'Save study evidence')
        return self.git('rev-parse', 'HEAD')

    def definition(self, name):
        return {
            'format': 'tuldok_definition_v1', 'kind': 'benchmark', 'title': name,
            'subjects': [{'name': 'fit', 'recipe': f'recipes/{name}'}],
            'metrics': [{'id': 'cost', 'title': 'Median cost per output', 'better': 'lower', 'units': 'ms/output'}],
            'cases': {'count': 64},
            'earlier_work': {'rebuild': 'no', 'reason': 'Historical benchmark'},
        }

    def benchmark(self, name, horizon, value):
        self.write(f'benchmarks/{name}.json', self.definition(name))
        self.write(f'recipes/{name}.json', {
            'format': 'tuldok_definition_v1', 'kind': 'recipe', 'title': name,
            'earlier_work': {'rebuild': 'no', 'reason': 'Historical fit'},
            'run': {'command': ['python', 'train.py'], 'environment': 'environments/python',
                    'settings': {'horizons': horizon},
                    'inputs': {'data': 'datasets/train'}},
        })
        self.write(f'results/{name}.csv', results.write_results([self.row(value)]))

    @staticmethod
    def row(value, *, producer=''):
        return results.SummaryRow('fit', 'cost', '', 64, 0, *[value] * 6, '',
                                  '2026-10-26', producer=producer)

    def compare(self, revision=None, **changes):
        args = {'revision': self.revision if revision is None else revision,
                'baseline_benchmark': 'benchmarks/short', 'baseline_subject': 'fit',
                'candidate_benchmark': 'long', 'candidate_subject': 'fit', 'metric': 'cost'}
        args.update(changes)
        return saved_comparison.compare(self.project, **args)

    def test_nested_git_citations_and_clear_unknowns(self):
        self.write('results/short.csv', results.write_results([self.row(999.0)]))
        (self.project / 'recipes/long.json').unlink()
        answer = self.compare()
        self.assertEqual(answer['format'], 'tuldok_saved_comparison_v1')
        self.assertEqual(answer['project_path'], 'nested/study')
        self.assertEqual(answer['manifest']['blob'],
                         self.git('rev-parse', f'{self.revision}:nested/study/tuldok.json'))
        self.assertEqual(answer['baseline']['summary']['statistics']['median'], 4.0)
        self.assertEqual(answer['candidate']['summary']['statistics']['median'], 2.0)
        self.assertEqual(answer['baseline']['summary']['producer_binding'], 'unbound')
        self.assertIsNone(answer['baseline']['summary']['producer_commit'])
        self.assertEqual(answer['baseline']['evidence']['summary'],
                         {'path': 'results/short.csv',
                          'blob': self.git('rev-parse', f'{self.revision}:nested/study/results/short.csv')})
        self.assertEqual(answer['pairing']['state'], 'unavailable')
        factors = answer['factors']
        self.assertEqual(factors['declared_training_settings'],
                         {'state': 'changed', 'changed_keys': ['horizons'], 'omitted_keys': 0})
        self.assertEqual(factors['declared_training_inputs']['state'], 'same')
        self.assertEqual(factors['measured_case_count']['state'], 'same')
        self.assertEqual(factors['actual_cases']['state'], 'unknown')
        self.assertEqual(factors['actual_training_compute']['state'], 'unknown')
        self.assertEqual(factors['producer_commit']['state'], 'unknown')

    def test_reopen_in_a_fresh_clone_and_refuse_altered_reports(self):
        original = self.compare()
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            checkout = destination / 'clone'
            subprocess.run(['git', 'clone', '--quiet', '--no-local', str(self.repository),
                            str(checkout)], check=True)
            other_project = checkout / 'nested' / 'study'
            (other_project / 'results' / 'short.csv').write_text('dirty,ignored')
            review = destination / 'review.json'
            encoded = json.dumps(original, sort_keys=True, ensure_ascii=True, indent=4)
            review.write_text(encoded, encoding='utf-8')
            self.assertEqual(saved_comparison.check_review(other_project, review), original)
            self.assertEqual(review.read_text(encoding='utf-8'), encoded)

            for change in (
                    lambda report: report.update(project_path='other/study'),
                    lambda report: report['manifest'].update(blob='0' * 40),
                    lambda report: report['baseline']['summary'].update(count=True),
                    lambda report: report['baseline']['evidence']['summary'].update(path='untrusted.csv')):
                report = json.loads(encoded)
                change(report)
                review.write_text(json.dumps(report), encoding='utf-8')
                with self.subTest(change=change), self.assertRaises(snapshot.SnapshotError) as failure:
                    saved_comparison.check_review(other_project, review)
                self.assertEqual(failure.exception.code, 'stale')

            # Float coercion alone would hide this change.
            review.write_text(encoded.replace('"median": 4.0', '"median": 4.00000000000000001'), encoding='utf-8')
            with self.assertRaises(snapshot.SnapshotError) as failure:
                saved_comparison.check_review(other_project, review)
            self.assertEqual(failure.exception.code, 'stale')

            review.write_text(encoded.replace(self.revision, '0' * 40, 1), encoding='utf-8')
            with self.assertRaises(snapshot.SnapshotError) as failure:
                saved_comparison.check_review(other_project, review)
            self.assertEqual(failure.exception.code, 'unknown-commit')

            review.unlink()
            review.symlink_to(other_project / 'tuldok.json')
            with self.assertRaises(snapshot.SnapshotError) as failure:
                saved_comparison.check_review(other_project, review)
            self.assertEqual(failure.exception.code, 'invalid')

    def test_coverage_does_not_interpret_unrepresentable_counts(self):
        definition = self.definition('short')
        definition['summary'] = {'statistics': ['median']}
        definition['assessment'] = {'tolerances': {'cost': {'absolute': 0, 'relative': 0}}}
        # A float that parses as 8.0, an empty declaration, and a nonportable
        # integer must not be used for an exact denominator.
        for count in (8.0, 0, 2**53):
            with self.subTest(count=count):
                definition['cases']['count'] = count
                self.write('benchmarks/short.json', definition)
                revision = self.commit()
                report = self.compare(revision)
                _, context = saved_comparison.check_review_bytes(
                    self.project, json.dumps(report).encode(), include_coverage=True)
                self.assertEqual(context['baseline'], {
                    'state': 'unknown', 'measured_observations': 64, 'reported_unavailable_observations': 0,
                    'declared_expected_observations': None, 'declaration': None,
                    'measurement_availability': 'all-reported-measured', 'reported_minus_expected_observations': None,
                })

    def test_matching_reported_total_can_contain_no_measurements(self):
        definition = self.definition('short')
        definition['summary'] = {'statistics': ['median']}
        definition['assessment'] = {'tolerances': {'cost': {'absolute': 0, 'relative': 0}}}
        self.write('benchmarks/short.json', definition)
        row = results.SummaryRow('fit', 'cost', '', 0, 64, *[None] * 6, '', '2026-10-26')
        self.write('results/short.csv', results.write_results([row]))
        report = self.compare(self.commit())
        _, context = saved_comparison.check_review_bytes(
            self.project, json.dumps(report).encode(), include_coverage=True)
        self.assertEqual(context['baseline'], {
            'state': 'count-matches', 'measured_observations': 0, 'reported_unavailable_observations': 64,
            'declared_expected_observations': 64, 'declaration': 'cases.count',
            'measurement_availability': 'none-reported-measured', 'reported_minus_expected_observations': 0,
        })

    def test_accounting_reports_overage_and_never_rounds_nonportable_residual(self):
        definition = self.definition('short')
        definition['cases']['count'] = 12
        definition['summary'] = {'statistics': ['median']}
        definition['assessment'] = {'tolerances': {'cost': {'observations': 9, 'absolute': 0, 'relative': 0}}}
        self.write('benchmarks/short.json', definition)
        for measured, unavailable, expected in ((9, 1, 1), (1, 1, -7), (9, 0, 0),
                                                (2**53 - 1, 2**53 - 1, None), (2**53, 0, None)):
            with self.subTest(measured=measured, unavailable=unavailable):
                values = results.SummaryRow('fit', 'cost', '', measured, unavailable, *[4.0] * 6,
                                            '', '2026-10-26')
                self.write('results/short.csv', results.write_results([values]))
                report = self.compare(self.commit())
                raw = json.dumps(report).encode()
                verified, context = saved_comparison.check_review_bytes(self.project, raw, include_coverage=True)
                self.assertEqual(verified, report)
                self.assertEqual(saved_comparison.check_review_bytes(self.project, raw), report)
                self.assertNotIn('coverage', report)
                self.assertEqual(context['baseline']['declared_expected_observations'], 9)
                self.assertEqual(context['baseline']['reported_minus_expected_observations'], expected)
                self.assertEqual(context['baseline']['state'],
                                 'unknown' if measured >= 2**53 else
                                 'count-matches' if expected == 0 else 'count-differs')

    def test_missing_recipe_is_not_same(self):
        (self.project / 'recipes/long.json').unlink()
        answer = self.compare(self.commit())
        self.assertIsNone(answer['candidate']['evidence']['recipe'])
        self.assertEqual(answer['factors']['declared_training_settings']['state'], 'unknown')

    def test_exact_numeric_settings_and_reordered_keys(self):
        prefix = ('{"format":"tuldok_definition_v1","kind":"recipe","title":"Recipe",'
                  '"run":{"command":["python","train.py"],"environment":"environments/python","settings":')
        self.write('recipes/short.json', prefix + '{"value":0.1000000000000000001,"map":{"a":1,"b":2}}}}')
        self.write('recipes/long.json', prefix + '{"map":{"b":2,"a":1},"value":0.1000000000000000002}}}')
        answer = self.compare(self.commit())
        self.assertEqual(answer['factors']['declared_training_settings'],
                         {'state': 'changed', 'changed_keys': ['value'], 'omitted_keys': 0})

    def test_metric_mismatch_does_not_turn_into_a_delta(self):
        definition = self.definition('long')
        definition['metrics'][0]['units'] = 'seconds/output'
        self.write('benchmarks/long.json', definition)
        answer = self.compare(self.commit())
        self.assertEqual(answer['factors']['declared_metric']['state'], 'changed')
        self.assertNotIn('delta', answer)

    def test_changed_producer_rejected(self):
        self.write('results/long.csv', results.write_results([self.row(2.0, producer='recipes/short')]))
        with self.assertRaises(snapshot.SnapshotError) as failure:
            self.compare(self.commit())
        self.assertEqual(failure.exception.code, 'stale')

    def test_duplicate_and_nonfinite_selected_rows_rejected(self):
        valid = results.write_results([self.row(2.0)])
        cases = (valid + valid.splitlines(keepends=True)[1], valid.replace('2.0', '2e999'))
        for invalid in cases:
            with self.subTest(invalid=invalid):
                self.write('results/long.csv', invalid)
                with self.assertRaises(snapshot.SnapshotError) as failure:
                    self.compare(self.commit())
                self.assertEqual(failure.exception.code, 'invalid')

    def test_non_repository_is_not_misreported_as_missing_commit(self):
        missing = self.repository.parent / 'this-tuldok-path-does-not-exist'
        with self.assertRaises(snapshot.SnapshotError) as failure:
            saved_comparison.compare(missing, revision=self.revision, baseline_benchmark='short',
                                     baseline_subject='fit', candidate_benchmark='long',
                                     candidate_subject='fit', metric='cost')
        self.assertEqual(failure.exception.code, 'not-in-git')

    def test_revision_and_path_refusals(self):
        for arguments, code in (({'revision': 'HEAD'}, 'invalid'),
                                ({'revision': '0' * 40}, 'unknown-commit'),
                                ({'baseline_benchmark': '../not-a-benchmark'}, 'invalid'),
                                ({'baseline_subject': 'not-found'}, 'not-found'),
                                ({'candidate_benchmark': 'short'}, 'invalid')):
            with self.subTest(arguments=arguments), self.assertRaises(snapshot.SnapshotError) as failure:
                self.compare(**arguments)
            self.assertEqual(failure.exception.code, code)
        self.git('tag', '-am', 'Saved comparison', 'saved-comparison', self.revision)
        with self.assertRaises(snapshot.SnapshotError) as failure:
            self.compare(self.git('rev-parse', 'saved-comparison'))
        self.assertEqual(failure.exception.code, 'invalid')
        victim = self.project / 'results/long.csv'
        victim.unlink()
        victim.symlink_to('short.csv')
        with self.assertRaises(snapshot.SnapshotError) as failure:
            self.compare(self.commit())
        self.assertEqual(failure.exception.code, 'not-found')


if __name__ == '__main__':
    unittest.main()
