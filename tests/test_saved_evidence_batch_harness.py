"""The optional batch gateway preserves packet parity and fails atomically."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / 'docs/plans/saved-evidence/harness.py'
spec = importlib.util.spec_from_file_location('saved_harness', path)
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)


class BatchHarnessTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = ('K1', 'learned'), ('K4', 'learned')
        self.files = {}
        self.reports = []
        metrics = ['loss', 'time']
        for group in ('K1', 'K4'):
            self.files[group + '-def'] = json.dumps({'metrics': [
                {'id': m, 'units': 'x', 'better': 'lower'} for m in metrics]}).encode()
            self.files[group + '-csv'] = (
                'subject,metric,group,count,unavailable,mean,median,p10,p90,min,max\n' +
                ''.join(h.SUBJECTS[group]['learned'] + ',' + m + ',,2,0,1,1,1,1,1,1\n'
                        for m in metrics)).encode()
        for metric in metrics:
            p = {'revision': h.REV, 'metric': metric, 'pairing': {'state': 'unavailable'}}
            for side, group in [('baseline', 'K1'), ('candidate', 'K4')]:
                p[side] = {'benchmark': 'benchmarks/' + h.BENCH[group],
                           'subject': h.SUBJECTS[group]['learned'],
                           'metric': {'id': metric, 'units': 'x', 'better': 'lower'},
                           'summary': {'count': 2, 'unavailable': 0,
                                       'statistics': dict.fromkeys(h.STATS, 1.0)}}
            self.reports.append(p)

    def test_all_reports_checked_in_order(self):
        with patch.object(h, 'comparison', return_value=self.reports) as call:
            self.assertEqual(h.compare_many_checked(None, None, self.files, self.a, self.b,
                                                   ['loss', 'time']), self.reports)
            self.assertTrue(call.call_args.kwargs['batch'])
        bad = copy.deepcopy(self.reports)
        bad[1]['candidate']['summary']['count'] = 999
        with patch.object(h, 'comparison', return_value=bad), self.assertRaises(ValueError):
            h.compare_many_checked(None, None, self.files, self.a, self.b, ['loss', 'time'])

    def test_bad_selection_or_response_refuses(self):
        for metrics in ([], ['loss', 'loss'], ['missing'], ['loss'] * 17):
            with self.subTest(metrics=metrics), patch.object(h, 'comparison') as call:
                with self.assertRaises(ValueError):
                    h.compare_many_checked(None, None, self.files, self.a, self.b, metrics)
                call.assert_not_called()
        for reports in (self.reports[:1], list(reversed(self.reports)), {}, None):
            with self.subTest(reports=reports), patch.object(h, 'comparison', return_value=reports):
                with self.assertRaises(ValueError):
                    h.compare_many_checked(None, None, self.files, self.a, self.b, ['loss', 'time'])

    def test_opt_in_and_route_are_both_required(self):
        command = 'compare-many K1 learned K4 learned loss time'.split()
        for owner, route in [({}, 'candidate'), ({'batch_metrics': True}, 'flat')]:
            with self.assertRaises(ValueError):
                h.extract_data(command, self.files, owner, route)
        owner = {'batch_metrics': True, 'tuldok': '/candidate', 'lab': '/lab'}
        with patch.object(h, 'compare_many_checked', return_value=self.reports):
            self.assertEqual(json.loads(h.extract_data(command, self.files, owner, 'candidate')),
                             self.reports)


class SubjectNamesTests(unittest.TestCase):
    def test_all_eight_alias_and_identity_forms(self):
        for group, panel in h.SUBJECTS.items():
            for alias, identity in panel.items():
                for value in (alias, identity):
                    with self.subTest(group=group, value=value):
                        self.assertEqual(h.subject_alias(group, value), alias)

    def test_wrong_panel_and_unsafe_names_refused(self):
        for group, value in [('K1', 'b4-fixed-viscosity'), ('K4', 'f64-n1-k1'),
                             ('K0', 'learned'), ('K1', '../f64'), ('K1', 'Learned')]:
            with self.subTest(group=group, value=value), self.assertRaises(ValueError):
                h.subject_alias(group, value)

    def test_gateway_normalizes_both_comparison_routes_and_rows(self):
        owner = {'tuldok': '/app', 'lab': '/lab', 'batch_metrics': True}
        with patch.object(h, 'parse_rows', return_value={}) as read:
            h.extract_data(['rows', 'K1', 'b1-fixed-viscosity'], {}, owner, 'flat')
            read.assert_called_once_with({}, 'K1', 'learned')
        for operation, function, tail in [('compare', 'compare_checked', ['loss']),
                                           ('compare-many', 'compare_many_checked', ['loss', 'time'])]:
            command = [operation, 'K1', 'b1-fixed-viscosity', 'K4', 'f64-n1-k4', *tail]
            with patch.object(h, function, return_value={}) as compare:
                h.extract_data(command, {}, owner, 'candidate')
                self.assertEqual(compare.call_args.args[3:5], (('K1', 'learned'), ('K4', 'f64')))
            with self.assertRaises(ValueError):
                h.extract_data(command, {}, owner, 'flat')
