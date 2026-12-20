"""Read-only agent surface wiring, with no configured database or product execution."""
import contextlib
import io
import json
import types
import unittest
from unittest.mock import patch

import tuldok_project
from tuldok_project import __main__ as cli, v1


class DecisionSurface(unittest.TestCase):
    def parse(self, *args):
        return cli._parser().parse_args(['decision-review', 'project', 'steps/candidate', *args])

    def test_explicit_options_and_no_execution_flags(self):
        args = self.parse('--json', '--output', 'cases', '--next-step', 'Review a repair.',
                          '--expected-producer', 'a' * 32, '--expected-latest', 'b' * 32,
                          '--rule', 'rule.json', '--group-csv', 'c' * 40, 'cal.csv', 'eval.csv',
                          'device', 'fixture')
        self.assertEqual(args.reference, 'steps/candidate')
        self.assertEqual(args.group_csv[-2:], ['device', 'fixture'])
        self.assertEqual(args.next_step, 'Review a repair.')
        for flag in ('--yes', '--build', '--execute', '--rebind', '--keep', '--discard'):
            with self.subTest(flag=flag), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    self.parse(flag)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.parse('--group-csv', 'a', 'b', 'c', 'd', 'e',
                       '--group-membership', 'a', 'b', 'c')

    def test_requires_rule_instead_of_accepting_an_unverified_report(self):
        with self.assertRaises(cli.UsageError):
            cli._decision_review(self.parse('--comparison', 'report.json'), 'not-opened')

    def test_cli_forwards_only_explicit_selectors(self):
        result = {'format': 'tuldok_decision_review_v1', 'relation': 'newer-attempt',
                  'retained': {'state': 'retained'}, 'latest_attempt': {'state': 'failed'},
                  'input_check': {'state': 'refused'}, 'scientific_verification': False}
        with patch.object(v1, 'Project') as project:
            project.return_value.__enter__.return_value.decision_review.return_value = result
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = cli._decision_review(self.parse('--json', '--rule', 'rule.json',
                                                        '--group-membership', 'a' * 40,
                                                        'cal.json', 'eval.json'), 'dsn')
            self.assertEqual(status, 0)
            self.assertEqual(json.loads(out.getvalue()), result)
            project.assert_called_once_with('project', dsn='dsn')
            project.return_value.__enter__.return_value.decision_review.assert_called_once_with(
                'steps/candidate', output=None, input_check={
                    'directory': 'project', 'rule': 'rule.json',
                    'membership': ['a' * 40, 'cal.json', 'eval.json']},
                next_step=None, expected_producer=None, expected_latest=None)

    def test_default_never_requests_an_input_check(self):
        out = io.StringIO()
        with patch.object(v1, 'Project') as project, contextlib.redirect_stdout(out):
            project.return_value.__enter__.return_value.decision_review.return_value = {
                'retained': {'state': 'absent', 'producer': None},
                'latest_attempt': {'state': 'absent', 'run': None}}
            self.assertEqual(cli._decision_review(self.parse(), 'dsn'), 0)
            self.assertIsNone(project.return_value.__enter__.return_value.decision_review.call_args.kwargs['input_check'])
        self.assertIn('producer unavailable', out.getvalue())
        self.assertIn('run unavailable', out.getvalue())

    def test_python_delegates_to_core_with_same_connected_client(self):
        client = v1.Project.__new__(v1.Project)
        fake = types.ModuleType('tuldok_project.decision_review')
        fake.Refused = type('Refused', (ValueError,), {})
        seen = []
        def read(*args, **kwargs):
            seen.append((args, kwargs))
            return {'scientific_verification': False}
        fake.read = read
        with patch.object(tuldok_project, 'decision_review', fake, create=True):
            result = client.decision_review('steps/x', output='cases', next_step='Inspect.',
                                            expected_latest='f' * 32)
        self.assertFalse(result['scientific_verification'])
        self.assertIs(seen[0][0][0], client)
        self.assertEqual(seen[0][0][1], 'steps/x')
        self.assertEqual(seen[0][1]['expected_latest'], 'f' * 32)

    def test_core_refusal_becomes_typed_public_error_without_raw_reason(self):
        fake = types.ModuleType('tuldok_project.decision_review')
        class Refused(ValueError):
            code = 'stale'
        fake.Refused = Refused
        def read(*args, **kwargs):
            raise Refused('/private/data/secret')
        fake.read = read
        with patch.object(tuldok_project, 'decision_review', fake, create=True):
            with self.assertRaises(v1.Error) as found:
                v1.Project.__new__(v1.Project).decision_review('steps/x')
        self.assertEqual(found.exception.code, 'stale')
        self.assertNotIn('secret', str(found.exception))


if __name__ == '__main__':
    unittest.main()
