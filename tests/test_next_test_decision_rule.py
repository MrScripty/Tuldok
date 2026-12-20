"""Structural declarations are not scientific verification or permission to execute."""
from contextlib import redirect_stdout
from copy import deepcopy
from decimal import Decimal
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tuldok_project import decision_rule as d, snapshot


def valid():
    return {'format': d.FORMAT, 'question': 'Does the change hold on independent people?',
            'sampling': {'state': 'declared', 'unit': 'person', 'population': 'held-out people',
                         'basis': '100 people, 600 augmented images; unit is person, not image'},
            'endpoint': {'metric': 'accuracy', 'statistic': 'mean', 'units': 'fraction',
                         'scope': 'one held-out evaluation per person'},
            'held_fixed': ['training budget', 'evaluation people'], 'changed': ['architecture'],
            'explanations': [{'explanation': 'capacity helps', 'prediction': 'gain exceeds threshold',
                              'favor_range': [0.02, 1]},
                             {'explanation': 'gain disappears', 'prediction': 'negative gain',
                              'favor_range': [-1, -0.02]}],
            'inconclusive': 'Gain between -0.02 and 0.02 or uncertainty crossing decision ranges.'}


class DecisionRuleTests(unittest.TestCase):
    def test_declarations_not_certification(self):
        result = d.preflight(valid())
        self.assertEqual(result['state'], 'declared')
        self.assertFalse(result['scientific_verification'])
        self.assertIsNone(result['comparison_evidence'])

    def test_optional_operation_preserves_legacy_and_explicit_unknown(self):
        self.assertEqual(d.preflight(valid())['state'], 'declared')
        for operation in ('unknown', 'absolute_summary', 'candidate_minus_baseline'):
            r = valid()
            r['endpoint']['operation'] = operation
            self.assertEqual(d.preflight(r)['state'], 'declared')
        for operation in (None, [], {}, True, 'ratio', 'candidate-minus-control'):
            r = valid()
            r['endpoint']['operation'] = operation
            result = d.preflight(r)
            self.assertEqual(result['state'], 'conflicting')
            self.assertIn({'field': '/endpoint/operation', 'kind': 'unsupported-operation'}, result['issues'])

    def test_generic_scopes(self):
        for unit, scope in [('episode', 'fixed 10 episode returns'),
                            ('request', 'full-request p95 latency, not per-item throughput'),
                            ('time series', 'same 12-month forecast horizon')]:
            r = valid()
            r['sampling']['unit'] = unit
            r['endpoint']['scope'] = scope
            self.assertEqual(d.preflight(r)['state'], 'declared')

    def test_unknown_does_not_become_declared_sampling(self):
        r = valid()
        r['sampling'] = {'state': 'unknown', 'reason': 'No participant IDs in exported summary'}
        result = d.preflight(r)
        self.assertEqual(result['state'], 'declared')
        self.assertEqual(result['sampling'], 'unknown')

    def test_missing_fields_and_wrong_types_do_not_crash(self):
        for path in ['inconclusive', 'sampling', 'endpoint', 'changed', 'explanations']:
            r = valid()
            del r[path]
            self.assertIn(d.preflight(r)['state'], ('missing', 'conflicting'))
        for x in [[], {}, None, True]:
            r = valid()
            r['endpoint']['statistic'] = x
            self.assertEqual(d.preflight(r)['state'], 'missing')

    def test_unknown_fields_and_contradictory_sampling_refused(self):
        r = valid()
        r['execute'] = ['python', 'untrusted.py']
        self.assertEqual(d.preflight(r)['state'], 'conflicting')
        r = valid()
        r['sampling']['state'] = 'unknown'
        r['sampling']['reason'] = 'missing evidence'
        self.assertEqual(d.preflight(r)['state'], 'conflicting')

    def test_ranges_and_identical_predictions(self):
        for bounds in ([0, 1], [-0.03, 0.05], [2, 1], [True, 1], [float('inf'), 3]):
            r = valid()
            r['explanations'][1]['favor_range'] = bounds
            self.assertEqual(d.preflight(r)['state'], 'conflicting')
        r = valid()
        r['explanations'][1]['prediction'] = r['explanations'][0]['prediction']
        self.assertEqual(d.preflight(r)['state'], 'conflicting')

    def test_high_precision_ranges_do_not_collapse(self):
        r = valid()
        r['explanations'][0]['favor_range'] = [Decimal('1.00000000000000001'), Decimal('2')]
        r['explanations'][1]['favor_range'] = [Decimal('0'), Decimal('1.00000000000000000')]
        self.assertEqual(d.preflight(r)['state'], 'declared')

    def test_factor_both_changed_and_held(self):
        r = valid()
        r['changed'].append(' training budget ')
        self.assertEqual(d.preflight(r)['state'], 'conflicting')

    def test_rule_snapshot_and_recheck(self):
        comparison = {'revision': 'a' * 40, 'project_path': 'project', 'manifest': {'blob': '1'},
                      'metric': 'accuracy',
                      'baseline': {'metric': {'units': 'fraction'}, 'evidence': {'summary': {'blob': '2'}}},
                      'candidate': {'metric': {'units': 'fraction'}, 'evidence': {'summary': {'blob': '3'}}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'rule.json')
            path.write_text(json.dumps(valid()))
            with patch.object(d.saved_comparison, 'check_review', return_value=comparison) as check:
                result = d.read('/project', path, comparison_path='/explicit/saved.json')
                check.assert_called_once_with('/project', '/explicit/saved.json')
                self.assertEqual(result['state'], 'declared')
                self.assertEqual(len(result['rule_sha256']), 64)
                self.assertEqual(result['comparison_evidence']['revision'], 'a' * 40)
                comparison['metric'] = 'latency'
                self.assertEqual(d.read('/project', path, comparison_path='/explicit/saved.json')['state'],
                                 'conflicting')
            with patch.object(d.saved_comparison, 'check_review',
                              side_effect=snapshot.SnapshotError('changed', 'stale')):
                with self.assertRaises(snapshot.SnapshotError):
                    d.read('/project', path, comparison_path='/explicit/saved.json')
            self.assertEqual(set(Path(tmp).iterdir()), {path})

    def test_existing_explicit_comparison_requires_report_units(self):
        report = {'revision': 'a' * 40, 'project_path': '.', 'manifest': {}, 'metric': 'accuracy',
                  'baseline': {'metric': {'units': 'fraction'}, 'evidence': {}},
                  'candidate': {'metric': {}, 'evidence': {}}}
        rule = valid()
        description = d.comparison_endpoint_alignment(rule['endpoint'], report)
        self.assertEqual(description['state'], 'unknown')
        self.assertEqual(description['candidate_units'], 'unknown')
        explicitly_matched = d.preflight(rule, comparison=report)
        self.assertEqual(explicitly_matched['state'], 'conflicting')
        self.assertEqual(explicitly_matched['issues'], [{'field': '/endpoint', 'kind': 'comparison-mismatch'}])

    def test_decimal_exponent_too_small_to_represent_refuses_as_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'rule.json')
            rule = json.dumps(valid()).replace('0.02, 1', '1e-9999999999999999999999, 1')
            self.assertIn('1e-9999999999999999999999', rule)
            path.write_text(rule)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(d.main(['/unused', str(path)]), 1)
            self.assertEqual(json.loads(out.getvalue()), {'error': {'code': 'next-test-refused'}})

    def test_bad_json_symlink_and_oversize_refused_by_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'rule.json')
            for content in ['{"format":1,"format":2}', '{"x":NaN}', ' ' * (d.LIMIT + 1)]:
                path.write_text(content)
                with redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(d.main(['/unused', str(path)]), 1)
                self.assertEqual(json.loads(out.getvalue()), {'error': {'code': 'next-test-refused'}})
            path.unlink()
            path.symlink_to(Path(tmp, 'missing'))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(d.main(['/unused', str(path)]), 1)
