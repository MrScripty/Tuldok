"""Pinned summary arithmetic is not a scientific or execution decision."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

import test_tuldok_project_saved_comparison as fixtures
import test_next_test_decision_rule as rules
from tuldok_project import range_projection as p


class RangeProjectionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.SavedComparisonTests('test_nested_git_citations_and_clear_unknowns')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.project = self.fixture.project
        self.rule_path = self.fixture.repository / 'rule.json'
        self.report_path = self.fixture.repository / 'comparison.json'
        self.binding_path = self.fixture.repository / 'binding.json'
        self.rule = rules.valid()
        self.rule['endpoint'] = {'operation': 'absolute_summary', 'metric': 'cost', 'statistic': 'median', 'units': 'ms/output',
                                 'scope': 'absolute selected output summary, not a difference'}
        self.rule['explanations'][0]['favor_range'] = [2, 3]
        self.rule['explanations'][1]['favor_range'] = [4, 5]
        self.report = self.fixture.compare()
        self.binding = {'format': p.FORMAT, 'rule_sha256': '', 'comparison_sha256': '',
                        'side': 'candidate', 'benchmark': 'benchmarks/long', 'subject': 'fit',
                        'statistic': 'median', 'operation': 'absolute_summary'}
        self.save()

    def save(self):
        for path, value, pin in ((self.rule_path, self.rule, 'rule_sha256'),
                                 (self.report_path, self.report, 'comparison_sha256')):
            path.write_text(json.dumps(value), encoding='utf-8')
            self.binding[pin] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.binding_path.write_text(json.dumps(self.binding), encoding='utf-8')

    def call(self):
        return p.project(self.project, self.rule_path, self.report_path, self.binding_path)

    def cli(self):
        with redirect_stdout(io.StringIO()) as out:
            code = p.main(list(map(str, (self.project, self.rule_path,
                                        self.report_path, self.binding_path))))
        return code, json.loads(out.getvalue())

    def test_real_git_cli_exact_summary_and_no_writes(self):
        before = {f: f.read_bytes() for f in self.fixture.repository.rglob('*') if f.is_file()}
        code, result = self.cli()
        self.assertEqual(code, 0)
        self.assertEqual(result['value'], '2.0')
        self.assertEqual([m['contains_value'] for m in result['membership']], [True, False])
        self.assertFalse(result['scientific_verification'])
        for key in ('sampling', 'population_linkage', 'pairing', 'preregistration'):
            self.assertEqual(result[key], 'unknown')
        self.assertEqual(result['evidence']['revision'], self.fixture.revision)
        after = {f: f.read_bytes() for f in self.fixture.repository.rglob('*') if f.is_file()}
        self.assertEqual(before, after)

    def test_module_entry_point_synthetic_git_smoke(self):
        completed = subprocess.run(
            [sys.executable, '-m', 'tuldok_project.range_projection',
             *map(str, (self.project, self.rule_path, self.report_path, self.binding_path))],
            capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(completed.stdout)['value'], '2.0')
        self.assertEqual(completed.stderr, '')

    def test_boundaries_gaps_and_high_precision(self):
        for ranges, expected in [
            (([1, 2], [3, 4]), [True, False]),
            (([0, 1], [3, 4]), [False, False]),
            (([0, 1], [2, 3]), [False, True])]:
            for explanation, bounds in zip(self.rule['explanations'], ranges):
                explanation['favor_range'] = bounds
            self.save()
            self.assertEqual([m['contains_value'] for m in self.call()['membership']], expected)
        # Saved value 2.0 must not round a strictly larger lower bound down.
        self.rule_path.write_text(self.rule_path.read_text().replace('[2, 3]', '[2.00000000000000001, 3]'))
        self.binding['rule_sha256'] = hashlib.sha256(self.rule_path.read_bytes()).hexdigest()
        self.binding_path.write_text(json.dumps(self.binding))
        self.assertFalse(self.call()['membership'][1]['contains_value'])

    def test_unsupported_operations_statistics_and_selectors(self):
        for field, value in [('operation', 'delta'), ('operation', 'ratio'),
                             ('statistic', 'p95'), ('statistic', []), ('side', []),
                             ('side', 'other'), ('benchmark', 'benchmarks/short'),
                             ('subject', 'different')]:
            with self.subTest(field=field, value=value):
                original = self.binding[field]
                self.binding[field] = value
                self.save()
                self.assertEqual(self.cli(), (1, {'error': {'code': 'range-projection-refused'}}))
                self.binding[field] = original

    def test_missing_unknown_and_delta_rule_operations_refuse(self):
        # On the prior draft, matching metric/statistic/units and pins returned
        # arithmetic membership for this free-text delta rule against raw cost.
        self.rule['endpoint']['scope'] = 'signed candidate-minus-baseline cost change'
        for operation in (None, 'unknown', 'candidate_minus_baseline'):
            with self.subTest(operation=operation):
                if operation is None:
                    self.rule['endpoint'].pop('operation', None)
                else:
                    self.rule['endpoint']['operation'] = operation
                self.save()  # Re-pin rule deliberately: digest alone is not the guard.
                self.assertEqual(p.decision_rule.preflight(self.rule)['state'], 'declared')
                with patch.object(p.saved_comparison, 'check_review_bytes',
                                  wraps=p.saved_comparison.check_review_bytes) as recheck:
                    self.assertEqual(self.cli(), (1, {'error': {'code': 'range-projection-refused'}}))
                    self.assertEqual(recheck.call_count, 1)

    def test_accuracy_gain_rule_refuses_raw_point_eighty_two(self):
        # Authored synthetic aggregates: .82 level is not the .04 difference.
        # Commit this evidence normally, without depending on another PR's fixture.
        for name, value in (('short', .78), ('long', .82)):
            definition = self.fixture.definition(name)
            definition['metrics'] = [{'id': 'correct', 'title': 'Image accuracy',
                                      'units': 'fraction', 'better': 'higher'}]
            self.fixture.write(f'benchmarks/{name}.json', definition)
            row = fixtures.results.SummaryRow('fit', 'correct', '', 100, 0,
                                             *[value] * 6, '', '2026-12-19')
            self.fixture.write(f'results/{name}.csv', fixtures.results.write_results([row]))
        revision = self.fixture.commit()
        self.report = self.fixture.compare(revision=revision, metric='correct')
        self.rule['endpoint'] = {'metric': 'correct', 'statistic': 'mean', 'units': 'fraction',
                                 'scope': 'candidate-minus-baseline accuracy gain'}
        self.rule['explanations'][0]['favor_range'] = [.02, .06]
        self.rule['explanations'][1]['favor_range'] = [-.06, -.02]
        self.binding['statistic'] = 'mean'
        for operation in (None, 'candidate_minus_baseline'):
            if operation is not None:
                self.rule['endpoint']['operation'] = operation
            self.save()
            self.assertEqual(self.cli(), (1, {'error': {'code': 'range-projection-refused'}}))
        # A separate absolute-level rule deliberately targets the observed level.
        self.rule['endpoint']['operation'] = 'absolute_summary'
        self.rule['endpoint']['scope'] = 'absolute candidate image accuracy mean'
        self.rule['explanations'][0]['favor_range'] = [.80, .85]
        self.rule['explanations'][1]['favor_range'] = [.60, .70]
        self.save()
        result = self.call()
        self.assertEqual(result['value'], '0.82')
        self.assertEqual([m['contains_value'] for m in result['membership']], [True, False])
        self.assertFalse(result['scientific_verification'])

    def test_operation_guard_does_not_interpret_or_certify_prose(self):
        # Explicit author labeling is required, not an NLP scope validator.
        self.rule['endpoint']['scope'] = 'unverified author prose'
        self.save()
        code, output = self.cli()
        self.assertEqual(code, 0)
        self.assertEqual(output['operation'], 'absolute_summary')
        self.assertEqual(output['scope_validation'], 'not-performed')
        self.assertFalse(output['scientific_verification'])

    def test_rehashed_tampered_report_still_refuses(self):
        self.report['candidate']['summary']['statistics']['median'] = 22
        self.save()  # Exact byte pin alone must not substitute for the Git recheck.
        self.assertEqual(self.cli()[0], 1)

    def test_both_pins_required(self):
        for path in (self.rule_path, self.report_path):
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            self.assertEqual(self.cli()[0], 1)
            path.write_bytes(original)

    def test_mismatched_statistic_units_and_invalid_declarations(self):
        for field, value in [('statistic', 'mean'), ('units', 'seconds'), ('metric', 'accuracy')]:
            old = self.rule['endpoint'][field]
            self.rule['endpoint'][field] = value
            self.save()
            self.assertEqual(self.cli()[0], 1)
            self.rule['endpoint'][field] = old
        self.rule['explanations'][1]['favor_range'] = [2, 4]
        self.save()
        self.assertEqual(self.cli()[0], 1)

    def test_comparison_read_once_and_rechecked_from_captured_bytes(self):
        raw = self.report_path.read_bytes()
        read = p.folder.read
        with (patch.object(p.folder, 'read', wraps=read) as read_spy,
              patch.object(p.saved_comparison, 'check_review_bytes',
                           wraps=p.saved_comparison.check_review_bytes) as recheck):
            code, result = self.cli()
        self.assertEqual(code, 0)
        report_reads = [c for c in read_spy.call_args_list if Path(c.args[1]) == self.report_path]
        self.assertEqual(len(report_reads), 1)
        recheck.assert_called_once_with(str(self.project), raw)
        self.assertEqual(result['input_sha256']['comparison'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result['value'], '2.0')

    def test_unavailable_statistic_refused_even_with_valid_report(self):
        # Use a focused internal value check after a simulated successful recheck.
        self.report['candidate']['summary']['statistics']['median'] = None
        self.save()
        with patch.object(p.saved_comparison, 'check_review_bytes', return_value=self.report):
            self.assertEqual(self.cli()[0], 1)

    def test_strict_json_symlink_unknown_fields_and_limits(self):
        original = self.binding_path.read_bytes()
        for content in ('{"format":1,"format":2}', '{"x":NaN}', ' ' * (p.decision_rule.LIMIT + 1)):
            self.binding_path.write_text(content)
            self.assertEqual(self.cli()[0], 1)
        self.binding_path.write_bytes(original)
        self.binding['command'] = 'never-run'
        self.save()
        self.assertEqual(self.cli()[0], 1)
        self.binding_path.unlink()
        self.binding_path.symlink_to(self.rule_path)
        self.assertEqual(self.cli()[0], 1)
