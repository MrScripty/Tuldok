"""Read-only agent surface wiring, with no configured database or product execution."""
import contextlib
import io
import json
import os
import sys
import tempfile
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

    def test_report_alone_routes_to_offline_read_before_profile(self):
        from test_tuldok_project_saved_comparison import SavedComparisonTests

        fixture = SavedComparisonTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        report = fixture.compare()
        fixture.write('notes/report.json', report)
        fixture.commit()
        folder = str(fixture.project)
        path = str(fixture.project / 'notes/report.json')
        review = ['decision-review', folder, 'steps/candidate']

        def invoke(args):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = cli.main(args)
            return status, out.getvalue(), err.getvalue()

        advice = ('To inspect the saved comparison without a database or rule:\n'
                  '  tu compare-saved-evidence PROJECT --check-review FILE\n'
                  'Use --rule only when checking an existing authored rule.\n')
        missing_profile = (2, '', 'No database is set: pass --database-url or set TULDOK_DATABASE_URL.\n')
        with (patch.dict(os.environ, clear=True), patch.dict(sys.modules, {'psycopg': None}),
              patch.object(v1, 'Project', side_effect=AssertionError('opened project'))):
            with patch.object(cli.folder_reader, 'read', side_effect=AssertionError('read selected file')):
                for options in ([], ['--json', '--database-url', 'inert-configured-profile']):
                    self.assertEqual(invoke([*review, '--comparison', path, *options]), (2, '', advice))
                self.assertEqual(invoke([*review, '--group-membership', 'a' * 40, 'cal.json', 'eval.json']),
                                 missing_profile)
                self.assertEqual(invoke([*review, '--comparison', path, '--rule', 'existing.json']),
                                 missing_profile)
            status, out, err = invoke(['compare-saved-evidence', folder, '--check-review', path])
            self.assertEqual((status, err), (0, ''))
            self.assertEqual(json.loads(out), report)
            self.assertEqual(json.loads(out), v1.check_saved_evidence(folder, path))
        self.assertEqual(fixture.git('status', '--porcelain'), '')

    def test_cli_bare_name_is_an_exact_step_alias_without_a_lookup(self):
        reference = 'steps/candidate.v2_3-final'
        retained, latest, commit = 'a' * 32, 'b' * 32, 'c' * 40
        selected = {
            'products': [dict(reference=reference, run_id=retained, commit=commit, scratch=False, adopted=False)],
            'runs': [dict(reference=reference, id=latest, state='failed', commit=commit, exit_status=1)],
        }
        reads = []

        class Fixture:
            decision_review = v1.Project.decision_review

            def __init__(self, folder, *, dsn):
                if (folder, dsn) != ('local-project', 'inert'):
                    raise AssertionError('unexpected profile')

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def call(self, operation, **arguments):
                reads.append((operation, arguments))
                return {operation: selected[operation] if arguments['reference'] == reference else []}

        def invoke(target, *options):
            out, err = io.StringIO(), io.StringIO()
            reads.clear()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = cli.main(['decision-review', 'local-project', target, '--database-url', 'inert', *options])
            return (status, out.getvalue(), err.getvalue()), list(reads)

        def calls_for(ref):
            return [('products', {'reference': ref}), ('runs', {'reference': ref, 'limit': 1})]

        sdk = Fixture('local-project', dsn='inert')
        with self.assertRaises(v1.Error) as refused:
            sdk.decision_review(reference.split('/')[1])
        self.assertEqual(refused.exception.code, 'invalid-reference')
        self.assertFalse(reads)

        modules = {'psycopg': types.SimpleNamespace(Error=RuntimeError),
                   'metadata': types.SimpleNamespace(StorageError=RuntimeError),
                   'tuldok_project.store': types.SimpleNamespace(ProjectError=v1.Error)}
        with patch.dict(sys.modules, modules), patch.object(v1, 'Project', Fixture):
            pins = ('--expected-producer', retained, '--expected-latest', latest)
            for mode in ((), ('--json',)):
                full, explicit = invoke(reference, *mode, *pins)
                bare, observed = invoke(reference.split('/')[1], *mode, *pins)
                self.assertEqual(bare, full)
                self.assertEqual((bare[0], bare[2]), (0, ''))
                self.assertEqual(observed, explicit)
                self.assertEqual(observed, calls_for(reference) * 2)
            absent = 'm' * 120
            output, absent_reads = invoke(absent, '--json')
            self.assertEqual((output, absent_reads), invoke('steps/' + absent, '--json'))
            self.assertEqual((output[0], json.loads(output[1])['relation']), (0, 'no-product'))
            self.assertEqual(absent_reads, calls_for('steps/' + absent) * 2)
            output, stale_reads = invoke(reference.split('/')[1], '--expected-latest', 'd' * 32, '--json')
            self.assertEqual((output[0], output[1]), (1, ''))
            self.assertEqual(stale_reads, calls_for(reference))
            for invalid in ('benchmarks/candidate', './candidate', 'Candidate', 'candidate\n', 'n' * 121):
                with self.subTest(reference=invalid):
                    output, seen = invoke(invalid, '--json')
                    self.assertEqual((output[0], output[1]), (1, ''))
                    self.assertFalse(seen)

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

    def test_missing_output_recovers_metadata_without_replacing_pinned_run_ids(self):
        reference, retained, latest, commit = 'steps/candidate', 'a' * 32, 'b' * 32, 'c' * 40
        outputs = {'cases': {'role': 'file', 'path': '/private/cases.csv'}}
        rows = {'products': [{'reference': reference, 'run_id': retained, 'commit': commit,
                              'scratch': False, 'adopted': False, 'outputs': outputs}],
                'runs': [{'reference': reference, 'id': latest, 'commit': commit, 'state': 'failed', 'exit_status': 1}]}
        before = json.dumps(rows, sort_keys=True)
        calls = []
        observed = [('products', {'reference': reference}), ('runs', {'reference': reference, 'limit': 1})]

        class ReadOnlyFixture:
            decision_review = v1.Project.decision_review

            def __init__(self, folder, *, dsn):
                if (folder, dsn) != ('project', 'inert-only'):
                    raise AssertionError('unexpected profile')

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def call(self, operation, **arguments):
                calls.append((operation, arguments))
                return {operation: rows[operation]}

        selected = 'unrecorded-secret-name'
        with self.assertRaises(v1.Error) as sdk:
            ReadOnlyFixture('project', dsn='inert-only').decision_review(
                reference, output=selected, expected_producer=retained, expected_latest=latest)
        message = ('No retained file output matches that selection. Check the recorded output name, '
                   'or omit the output selector to review run metadata.')
        self.assertEqual((sdk.exception.code, str(sdk.exception)), ('output-not-found', message))
        self.assertEqual((sdk.exception.problems, sdk.exception.references, sdk.exception.files), ([], [], []))
        self.assertEqual(calls, observed)

        def invoke(*options, latest_id=latest):
            calls.clear()
            stdout, stderr = io.StringIO(), io.StringIO()
            argv = ['decision-review', 'project', reference, '--database-url', 'inert-only',
                    '--expected-producer', retained, '--expected-latest', latest_id, *options]
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                status = cli.main(argv)
            return status, stdout.getvalue(), stderr.getvalue()

        inert_modules = {'psycopg': types.SimpleNamespace(Error=RuntimeError),
                         'metadata': types.SimpleNamespace(StorageError=RuntimeError),
                         'tuldok_project.store': types.SimpleNamespace(ProjectError=v1.Error)}
        with patch.dict(sys.modules, inert_modules), patch.object(v1, 'Project', ReadOnlyFixture):
            for mode in ((), ('--json',)):
                self.assertEqual(invoke(*mode, '--output', selected), (1, '', message + '\n'))
                self.assertEqual(calls, observed)
            self.assertEqual(invoke('--json', latest_id='f' * 32),
                             (1, '', 'Decision review refused. Inspect the selected reference and expected run IDs.\n'))
            self.assertEqual(calls, observed)

            status, stdout, stderr = invoke('--json')
            self.assertEqual((status, stderr), (0, ''))
            outcome = json.loads(stdout)
            self.assertEqual((outcome['relation'], outcome['retained']['output']), ('different-attempt', None))
            self.assertEqual(outcome['retained']['producer']['run'], retained)
            self.assertEqual((outcome['latest_attempt']['run'], outcome['latest_attempt']['state']), (latest, 'failed'))
            self.assertFalse(outcome['scientific_verification'])
            self.assertEqual(calls, observed + observed)
            self.assertNotIn('/private/', stdout)
        self.assertEqual(json.dumps(rows, sort_keys=True), before)


    def test_no_git_scratch_preserves_exact_retained_and_failed_ids(self):
        from tuldok_project import snapshot

        reference, retained, latest, commit = 'steps/candidate', 'a' * 32, 'b' * 32, 'c' * 40
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {'GIT_CEILING_DIRECTORIES': os.path.dirname(directory)}):
                source = snapshot.prepare(directory, home=directory, scratch=True)
            self.assertEqual((source.scratch, source.commit), (True, ''))
            rows = {
                'products': [{'reference': reference, 'run_id': retained, 'commit': commit,
                              'scratch': False, 'adopted': False}],
                'runs': [{'reference': reference, 'id': latest, 'state': 'failed', 'exit_status': 1,
                          'scratch': source.scratch, 'commit': source.commit, 'problem': 'private fixture error'}],
            }
            calls = []

            class Fixture:
                decision_review = v1.Project.decision_review

                def __init__(self, folder, *, dsn):
                    if (folder, dsn) != (directory, 'inert-only'):
                        raise AssertionError('unexpected profile')

                def __enter__(self):
                    return self

                def __exit__(self, *_):
                    return False

                def call(self, operation, **arguments):
                    calls.append((operation, arguments))
                    return {operation: rows[operation]}

            expected = Fixture(directory, dsn='inert-only').decision_review(
                reference, expected_producer=retained, expected_latest=latest)
            self.assertEqual(expected['retained']['producer']['commit'], commit)
            self.assertEqual(expected['latest_attempt']['state'], 'failed')
            self.assertIsNone(expected['latest_attempt']['commit'])
            self.assertEqual(expected['latest_attempt']['run'], latest)
            self.assertFalse(expected['scientific_verification'])
            stdout, stderr = io.StringIO(), io.StringIO()
            modules = {'psycopg': types.SimpleNamespace(Error=RuntimeError),
                       'metadata': types.SimpleNamespace(StorageError=RuntimeError),
                       'tuldok_project.store': types.SimpleNamespace(ProjectError=v1.Error)}
            with (patch.dict(sys.modules, modules), patch.object(v1, 'Project', Fixture),
                  contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr)):
                status = cli.main(['decision-review', directory, reference, '--database-url', 'inert-only',
                                   '--expected-producer', retained, '--expected-latest', latest, '--json'])
            self.assertEqual((status, stderr.getvalue()), (0, ''))
            self.assertEqual(json.loads(stdout.getvalue()), expected)
            self.assertNotIn('private fixture error', stdout.getvalue())
            self.assertEqual(rows['runs'][0]['commit'], '')
            self.assertEqual(calls, [('products', {'reference': reference}),
                                     ('runs', {'reference': reference, 'limit': 1})] * 4)


if __name__ == '__main__':
    unittest.main()
