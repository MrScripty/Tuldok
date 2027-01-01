"""Public local evidence wrappers share the existing guarded CLI readers and refusals."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_tuldok_project_saved_comparison as fixtures
from tuldok_project import case_context, results, saved_comparison, snapshot, v1
from tuldok_project.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
GUARD = r'''
import importlib.abc, json, socket, subprocess, sys
attempts = []
class NoDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] == 'psycopg':
            attempts.append(fullname)
            raise ModuleNotFoundError('Driver deliberately unavailable', name=fullname)
sys.meta_path.insert(0, NoDriver())
try:
    import psycopg
except ModuleNotFoundError as error:
    assert error.name == 'psycopg'
else:
    raise AssertionError('Driver guard failed')
attempts.clear()
def forbidden(*a, **kw):
    raise AssertionError('No sockets or project processes are permitted')
socket.socket.connect = forbidden
original = subprocess.Popen
commands = []
def git_only(command, *a, **kw):
    assert isinstance(command, (list, tuple)) and command[0] == 'git', command
    assert command[1] == '-C' and command[3] in {'rev-parse', 'cat-file', 'ls-tree'}, command
    assert not kw.get('shell'), kw
    assert kw.get('env', {}).get('GIT_NO_LAZY_FETCH') == '1', kw
    commands.append(command)
    return original(command, *a, **kw)
subprocess.Popen = git_only
from tuldok_project import v1
mode, operation, directory, selection = sys.argv[1:]
selection = json.loads(selection)
if mode == 'api':
    try:
        result = v1.capabilities() if operation == 'capabilities' else getattr(v1, operation)(directory, **selection)
        print(json.dumps(result))
        status = 0
    except v1.Error as error:
        print(json.dumps({'error': {'code': error.code}}))
        status = 1
else:
    from tuldok_project.__main__ import main
    if operation == 'read_case_context':
        arguments = ['case-context', directory]
    else:
        arguments = ['compare-saved-evidence', directory]
        style = selection.pop('output_style', 'json') if operation == 'check_saved_evidence_note' else 'json'
        arguments.extend({'json': ['--json'], 'compact': ['--compact'], 'default': []}[style])
        if operation == 'compare_saved_evidence_coverage':
            arguments.append('--coverage')
    if operation == 'check_saved_evidence_note':
        arguments += ['--from-review-note', selection['path'], selection['revision']]
    else:
        for key, value in selection.items():
            arguments += ['--check-review' if key == 'path' else '--' + key.replace('_', '-')]
            arguments += value if isinstance(value, list) else [value]
    status = main(arguments)
assert not attempts
assert not any(n == 'psycopg' or n.startswith('psycopg.') for n in sys.modules)
assert not {'tuldok_project.store', 'tuldok_project.builds', 'tuldok_project.service'} & sys.modules.keys()
assert commands or operation == 'capabilities'
sys.exit(status)
'''


class PublicOfflineEvidence(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.SavedComparisonTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.project = self.fixture.project
        self.selection = dict(revision=self.fixture.revision, baseline_benchmark='short',
                              baseline_subject='fit', candidate_benchmark='long',
                              candidate_subject='fit', metric='cost')
        self.review = self.fixture.repository / 'comparison.json'
        self.review.write_text(json.dumps(saved_comparison.compare(self.project, **self.selection)))

    def paired(self, operation, selection, error=None, *, project=None):
        project = self.project if project is None else project
        before = {str(p): p.read_bytes() for p in project.rglob('*') if p.is_file()}
        env = {k: value for k, value in os.environ.items() if not k.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        reports = []
        for mode in ('api', 'cli'):
            run = subprocess.run([sys.executable, '-B', '-c', GUARD, mode, operation,
                                  str(project), json.dumps(selection)],
                                 cwd=project, env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, int(error is not None), run.stderr)
            report = json.loads(run.stdout)
            if error:
                self.assertEqual(report['error']['code'], error)
            else:
                self.assertEqual(run.stderr, '')
            reports.append(report)
        if not error:
            self.assertEqual(*reports)
        self.assertEqual(before, {str(p): p.read_bytes() for p in project.rglob('*') if p.is_file()})
        return reports[0]

    def test_guarded_compare_recheck_context_parity(self):
        report = self.paired('compare_saved_evidence', self.selection)
        self.assertEqual(report['pairing']['state'], 'unavailable')
        self.assertEqual(self.paired('check_saved_evidence', {'path': str(self.review)}), report)
        context = self.paired('read_case_context', dict(revision=self.fixture.revision,
                                                       benchmark='short', subject='fit'))
        self.assertFalse(context['scientific_verification'])
        self.assertEqual(set(context['sampling'].values()), {'unknown'})

    def test_pinned_review_has_sdk_and_cli_parity_in_a_cold_clone(self):
        original = json.loads(self.review.read_bytes())
        f = self.fixture
        f.write('notes/review.json', original)
        f.write('notes/unavailable.json', dict(original, revision='f' * len(f.revision)))
        delivery = f.commit()
        self.assertNotEqual(delivery, original['revision'])

        with tempfile.TemporaryDirectory() as scratch:
            clone = Path(scratch) / 'recipient'
            subprocess.run(['git', 'clone', '-q', '--no-local', str(f.repository), str(clone)], check=True)
            subprocess.run(['git', '-C', str(clone), 'remote', 'remove', 'origin'], check=True)
            project = clone / 'nested' / 'study'
            note = project / 'notes' / 'review.json'
            selection = dict(path='review.json', revision=delivery)
            for working in (None, 'Not the delivered note.'):
                with self.subTest(working=working):
                    if working is None:
                        note.unlink()
                    else:
                        note.write_text(working)
                    self.assertEqual(self.paired('check_saved_evidence_note', selection, project=project), original)
                    with self.assertRaises(v1.Error) as legacy:
                        v1.check_saved_evidence(project, note)
                    self.assertEqual(legacy.exception.code, 'invalid')

            for path, revision, code, remedy in (
                    ('review.json', '0' * len(delivery), 'unknown-commit', 'use-checkout-containing-revision'),
                    ('unavailable.json', delivery, 'unknown-commit', 'use-checkout-containing-revision'),
                    ('not-delivered.json', delivery, 'not-found', 'check-selection-and-committed-evidence')):
                selectors = dict(path=path, revision=revision)
                self.paired('check_saved_evidence_note', selectors, code, project=project)
                with self.assertRaises(v1.Error) as refused:
                    v1.check_saved_evidence_note(project, **selectors)
                self.assertEqual(refused.exception.code, code)
                self.assertIn(remedy, str(refused.exception))
                self.assertNotIn(str(clone), str(refused.exception))
            self.assertEqual(note.read_text(), 'Not the delivered note.')

    def test_pinned_review_stdout_reencodes_only_for_incompatible_streams(self):
        self.pinned_review_stdout('étude', exact_encoding='iso8859-1:strict',
                                  fallback_encodings=('ascii:strict', 'ascii:replace'), check_refusal=True)

    def test_pinned_review_stdout_rejects_non_roundtrip_codec(self):
        # cp932 encodes U+301C, but decoding the resulting bytes gives U+FF5E.
        self.assertEqual('〜'.encode('cp932').decode('cp932'), '～')
        self.pinned_review_stdout('study〜', fallback_encodings=('cp932:strict',))

    def pinned_review_stdout(self, name, *, exact_encoding=None, fallback_encodings, check_refusal=False):
        f = self.fixture
        project = self.project.with_name(name)
        self.project.rename(project)
        f.project = project
        evidence = f.commit()
        report = saved_comparison.compare(project, **dict(self.selection, revision=evidence))
        self.assertEqual(report['project_path'], f'nested/{name}')
        note = 'prior review.json'
        f.write('notes/' + note, report)
        delivery = f.commit()
        before = f.git('status', '--porcelain')
        env = {key: value for key, value in os.environ.items() if not key.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')

        def call(encoding, style, revision=delivery, path=note):
            selectors = json.dumps(dict(path=path, revision=revision, output_style=style))
            return subprocess.run([sys.executable, '-B', '-c', GUARD, 'cli', 'check_saved_evidence_note',
                                   str(project), selectors], cwd=project, capture_output=True,
                                  env=dict(env, PYTHONIOENCODING=encoding))

        for style, options in (('default', {'indent': 2}), ('compact', {'separators': (',', ':')})):
            with self.subTest(style=style):
                normal = call('utf-8:strict', style)
                unchanged = (json.dumps(report, ensure_ascii=False, default=str, **options) + '\n')
                self.assertEqual((normal.returncode, normal.stdout, normal.stderr),
                                 (0, unchanged.encode('utf-8'), b''))
                if exact_encoding:
                    unchanged_stream = call(exact_encoding, style)
                    self.assertEqual((unchanged_stream.returncode, unchanged_stream.stdout, unchanged_stream.stderr),
                                     (0, unchanged.encode(exact_encoding.split(':')[0]), b''))
                escaped = (json.dumps(report, ensure_ascii=True, default=str, **options) + '\n').encode('ascii')
                for stdout in fallback_encodings:
                    other = call(stdout, style)
                    self.assertEqual((other.returncode, other.stdout, other.stderr), (0, escaped, b''))
                    self.assertEqual(json.loads(other.stdout), json.loads(normal.stdout))

                if check_refusal:
                    absent = 'e' * len(delivery)
                    ordinary = call('utf-8:strict', style, absent)
                    fallback = call('ascii:strict', style, absent)
                    self.assertEqual((ordinary.returncode, ordinary.stdout, ordinary.stderr),
                                     (fallback.returncode, fallback.stdout, fallback.stderr))
                    self.assertEqual(fallback.returncode, 1)
                    self.assertIn(b'unknown-commit', fallback.stderr)
                    if style == 'compact':
                        self.assertEqual(json.loads(fallback.stdout)['error']['code'], 'unknown-commit')
                    else:
                        self.assertEqual(fallback.stdout, b'')
        self.assertEqual(f.git('status', '--porcelain'), before)

    def test_guarded_batch_has_same_single_report_and_typed_refusals(self):
        selection = dict(self.selection)
        del selection['metric']
        report = self.paired('compare_saved_evidence_many', dict(selection, metrics=['cost']))
        self.assertEqual(report, [saved_comparison.compare(self.project, **self.selection)])
        self.paired('compare_saved_evidence_many', dict(selection, metrics=['cost', 'missing']), 'not-found')
        self.paired('compare_saved_evidence_many', dict(selection, metrics=['cost', 'cost']), 'invalid')

    def test_guarded_coverage_separates_planned_expected_and_reported_counts(self):
        before = self.review.read_bytes()
        d = self.fixture
        for name, planned, override in [('short', 9, None), ('long', 12, 9)]:
            document = d.definition(name)
            document['cases']['count'] = planned
            document['summary'] = {'statistics': ['median']}
            rule = {'absolute': 0, 'relative': 0}
            if override is not None:
                rule['observations'] = override
            document['assessment'] = {'tolerances': {'cost': rule}}
            d.write(f'benchmarks/{name}.json', document)
        for name, measured, unavailable in [('short', 9, 0), ('long', 1, 1)]:
            row = results.SummaryRow('fit', 'cost', '', measured, unavailable, *[2.0] * 6, '', '2026-10-26')
            d.write(f'results/{name}.csv', results.write_results([row]))
        selected = dict(self.selection, revision=d.commit())
        direct = self.paired('compare_saved_evidence_coverage', selected)
        old = v1.compare_saved_evidence(self.project, **selected)
        rechecked, internal = saved_comparison.check_review_bytes(
            self.project, json.dumps(old).encode(), include_coverage=True)
        self.assertEqual(rechecked, old)
        self.assertEqual(self.review.read_bytes(), before)
        self.assertEqual(self.paired('check_saved_evidence', {'path': str(self.review)}), json.loads(before))
        self.assertEqual(direct['format'], 'tuldok_saved_comparison_coverage_v1')
        self.assertFalse(direct['scientific_verification'])
        self.assertEqual(direct['fit_scope'], 'not-checked')
        self.assertEqual(direct['pairing']['state'], 'unavailable')
        self.assertEqual(direct['sampling_unit'], 'unknown')
        self.assertEqual(direct['case_identity_coverage'], 'not-checked')
        for name, values in [('baseline', (9, 9, 'cases.count', 9, 0, 0)),
                             ('candidate', (12, 9, 'assessment.tolerances.observations', 1, 1, -7))]:
            side = direct[name]
            self.assertEqual(tuple(side[k] for k in ('declared_planned_cases', 'declared_expected_observations',
                                                    'declaration', 'measured_observations',
                                                    'reported_unavailable_observations',
                                                    'reported_minus_expected_observations')), values)
            self.assertEqual({key: side[key] for key in internal[name]}, internal[name])
            self.assertEqual(side['evidence'], {k: old[name]['evidence'][k] for k in ('definition', 'summary')})

    def test_coverage_has_no_extra_git_calls_or_default_contract_changes(self):
        with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            report = v1.compare_saved_evidence(self.project, **self.selection)
            ordinary_git = git.call_args_list.copy()
            git.reset_mock()
            coverage = v1.compare_saved_evidence_coverage(self.project, **self.selection)
            self.assertEqual(git.call_args_list, ordinary_git)
        self.assertEqual(coverage['candidate']['declared_planned_cases'], 64)
        self.assertEqual(coverage['candidate']['measured_observations'], 64)
        self.assertIsNone(coverage['candidate']['declared_expected_observations'])
        self.assertIsNone(coverage['candidate']['reported_minus_expected_observations'])
        self.assertEqual(coverage['candidate']['state'], 'unknown')
        self.assertNotIn('declared_planned_cases', report['candidate'])
        advertised = v1.capabilities()['offline_evidence']['compare_saved_evidence_coverage']
        self.assertEqual(advertised['result_keys'], list(coverage))
        self.assertEqual(advertised['result_format'], coverage['format'])

    def test_legacy_compact_prefixes_still_select_only_the_legacy_report(self):
        report = v1.compare_saved_evidence(self.project, **self.selection)
        arguments = ['compare-saved-evidence', str(self.project)]
        for key, value in self.selection.items():
            arguments.extend(['--' + key.replace('_', '-'), value])
        compact = json.dumps(report, ensure_ascii=False, separators=(',', ':')) + '\n'
        for spelling in ('--co', '--com', '--compact'):
            with self.subTest(spelling=spelling), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([*arguments, spelling]), 0)
                self.assertEqual(out.getvalue(), compact)
        for spelling in ('--c', '--ca'):
            with self.subTest(spelling=spelling), redirect_stdout(io.StringIO()) as out, \
                    redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught:
                main([*arguments, spelling])
            self.assertEqual(caught.exception.code, 2)
            self.assertIn(f'ambiguous option: {spelling} could match', err.getvalue())
            self.assertEqual(out.getvalue(), '')
        with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as caught:
            main(['compare-saved-evidence', '--help'])
        self.assertEqual(caught.exception.code, 0)
        self.assertNotIn('--co ', out.getvalue())

    def test_coverage_preserves_declared_zero_cases_but_not_as_a_denominator(self):
        d = self.fixture
        for name, explicit_zero in [('short', True), ('long', False)]:
            definition = d.definition(name)
            if explicit_zero:
                definition['cases']['count'] = 0
            else:
                del definition['cases']
            definition['summary'] = {'statistics': ['median']}
            definition['assessment'] = {'tolerances': {'cost': {'absolute': 0, 'relative': 0}}}
            d.write(f'benchmarks/{name}.json', definition)
        selected = dict(self.selection, revision=d.commit())
        direct = self.paired('compare_saved_evidence_coverage', selected)
        self.assertEqual(direct['baseline']['declared_planned_cases'], 0)
        self.assertIsNone(direct['candidate']['declared_planned_cases'])
        for arm in ('baseline', 'candidate'):
            self.assertEqual(direct[arm]['state'], 'unknown')
            self.assertIsNone(direct[arm]['declared_expected_observations'])
            self.assertIsNone(direct[arm]['reported_minus_expected_observations'])

    def test_coverage_refuses_conflicting_modes_before_git_and_hides_error_text(self):
        ordinary = ['compare-saved-evidence', str(self.project)]
        selected = ['--revision', self.selection['revision'], '--baseline-benchmark', 'short',
                    '--baseline-subject', 'fit', '--candidate-benchmark', 'long', '--candidate-subject', 'fit']
        with patch.object(snapshot, '_git', side_effect=AssertionError('Git ran')):
            for flags in (['--check-review', str(self.review)], [*selected, '--metrics', 'cost'],
                          [*selected, '--metric', 'cost', '--save-review', 'not-saved.json']):
                with self.subTest(flags=flags), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                    self.assertEqual(main([*ordinary, '--coverage', *flags]), 2)
                    self.assertEqual(out.getvalue(), '')
        with patch.object(saved_comparison, 'compare_coverage', side_effect=snapshot.SnapshotError(
                'private store path secret', 'stale')), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main([*ordinary, '--coverage', *selected, '--metric', 'cost']), 1)
        self.assertEqual(json.loads(out.getvalue())['error']['code'], 'stale')
        self.assertEqual(err.getvalue(), '')
        self.paired('compare_saved_evidence_coverage', dict(self.selection, revision='0' * 40), 'unknown-commit')
        self.paired('compare_saved_evidence_coverage', dict(self.selection, metric='missing'), 'not-found')
        self.fixture.write('results/long.csv', results.write_results([
            self.fixture.row(2.0, producer='recipes/short')]))
        self.paired('compare_saved_evidence_coverage', dict(self.selection, revision=self.fixture.commit()), 'stale')

    def test_saved_report_check_refuses_the_distinct_coverage_view(self):
        original = self.review.read_bytes()
        coverage = v1.compare_saved_evidence_coverage(self.project, **self.selection)
        self.review.write_text(json.dumps(coverage))
        # Wrong format is rejected before any Git read, so use the SDK here.
        with patch.object(snapshot, '_git', side_effect=AssertionError('Git ran')):
            with self.assertRaises(v1.Error) as refused:
                v1.check_saved_evidence(self.project, self.review)
        self.assertEqual(refused.exception.code, 'invalid')
        self.review.write_bytes(original)

    def test_guarded_unknown_revision_and_stale_refusals(self):
        self.paired('compare_saved_evidence', dict(self.selection, revision='0' * 40), 'unknown-commit')
        self.paired('read_case_context', dict(revision='0' * 40, benchmark='short', subject='fit'), 'unknown-commit')
        report = json.loads(self.review.read_text())
        report['candidate']['summary']['count'] = 99
        self.review.write_text(json.dumps(report))
        self.paired('check_saved_evidence', {'path': str(self.review)}, 'stale')
        report['revision'] = '0' * 40
        self.review.write_text(json.dumps(report))
        self.paired('check_saved_evidence', {'path': str(self.review)}, 'unknown-commit')

    def test_expected_errors_are_public_and_unexpected_errors_are_not_hidden(self):
        with self.assertRaises(v1.Error) as failure:
            v1.compare_saved_evidence(self.project, **dict(self.selection, revision='0' * 40))
        self.assertEqual(failure.exception.code, 'unknown-commit')
        self.assertIn('use-checkout-containing-revision', str(failure.exception))
        self.assertNotIn(str(self.project), str(failure.exception))
        with self.assertRaises(v1.Error) as failure:
            v1.check_saved_evidence(self.project, self.review.parent / 'absent.json')
        self.assertEqual(failure.exception.code, 'invalid')
        for directory in (None, 'bad\0directory'):
            with self.assertRaises(v1.Error) as failure:
                v1.compare_saved_evidence(directory, **self.selection)
            self.assertEqual(failure.exception.code, 'invalid')
        for module, function, public, arguments in (
                (saved_comparison, 'compare', v1.compare_saved_evidence, self.selection),
                (saved_comparison, 'check_review', v1.check_saved_evidence, {'path': self.review}),
                (saved_comparison, 'check_review_note', v1.check_saved_evidence_note,
                 {'path': 'review.json', 'revision': self.fixture.revision}),
                (case_context, 'inspect', v1.read_case_context,
                 dict(revision=self.fixture.revision, benchmark='short', subject='fit'))):
            with patch.object(module, function, side_effect=snapshot.SnapshotError(
                    '/private/owner/input secret selector stderr', 'unknown-commit')):
                with self.assertRaises(v1.Error) as failure:
                    public(self.project, **arguments)
                self.assertEqual(failure.exception.code, 'unknown-commit')
                self.assertNotIn('private', str(failure.exception))
                self.assertNotIn('secret', str(failure.exception))
                self.assertIn('use-checkout-containing-revision', str(failure.exception))
            with patch.object(module, function, side_effect=OSError('private detail')):
                with self.assertRaises(v1.Error) as failure:
                    public(self.project, **arguments)
                self.assertEqual(failure.exception.code, 'io-failed')
                self.assertNotIn('private detail', str(failure.exception))
            with patch.object(module, function, side_effect=RuntimeError('implementation bug')):
                with self.assertRaisesRegex(RuntimeError, 'implementation bug'):
                    public(self.project, **arguments)

    def test_saved_comparison_discovery_covers_the_public_signatures(self):
        import inspect
        offline = v1.capabilities()['offline_evidence']
        for name, reader in inspect.getmembers(v1, inspect.isfunction):
            if not name.startswith('compare_saved_'):
                continue
            with self.subTest(reader=name):
                spec = offline[name]
                self.assertEqual(spec['python'], 'v1.' + name)
                args = spec['arguments']
                params = inspect.signature(reader).parameters
                self.assertFalse(args['additionalProperties'])
                self.assertEqual(set(args['properties']), set(params))
                self.assertEqual(set(args['required']), {k for k, p in params.items() if p.default is p.empty})

    def test_saved_comparison_argument_bounds(self):
        from jsonschema import Draft202012Validator
        offline = v1.capabilities()['offline_evidence']
        metrics = offline['compare_saved_seed_metrics']['arguments']['properties']
        self.assertEqual([metrics[k]['maxItems'] for k in ('metrics', 'metric_pairs')], [16, 16])
        pair = dict(project='project', directory='outputs', benchmark='score', metric='error')
        weights = dict(directory='outputs', run='a', other_run='b', path='a.safetensors', other_path='b.safetensors')
        for reader, valid, invalid in (
            ('matrix', dict(project='project', directory='outputs', design='design.json'),
             [dict(limit=0), dict(limit=201), dict(expect_inventory='short'), dict(design=''),
              dict(case_ids=['a'], follow=True), dict(case_ids=[]), dict(case_ids=['a', 'a']),
              dict(case_ids=list(map(str, range(201))))]),
            ('cases', dict(pair, subject='x', baseline='y', also=['time'], trace_over=['view', 'l', 'r']),
             [dict(also=['a']*2), dict(trace_over=['view', 'l']), dict(limit=201)]),
            ('seeds', dict(pair, arms=['arm', 'x', 'y', 'z'], case_ids=['a']),
             [dict(arms=['arm', 'x']), dict(limit=0), dict(follow=True), dict(case_ids=[]),
              dict(case_ids=['a']*2), dict(case_ids=list(map(str, range(201))))]),
            ('seed_metrics', dict(project='project', directory='outputs', benchmark='score',
                                  metrics=['before', 'after'], arms=['arm', 'x'], paired_change='within-arm'),
             [dict(arms=['arm', 'x', 'y']), dict(paired_change='by-arm'), dict(metrics=['before'])]),
            ('seed_metrics', dict(project='project', directory='outputs', benchmark='score',
                                  metrics=['before', 'after'], arms=['arm', 'x', 'y'], paired_change='describe'),
             [dict(metrics=['before']), dict(arms=['arm', 'x', 'y', 'z']), dict(paired_change=True)]),
            ('seed_metrics', dict(project='project', directory='outputs', benchmark='score',
                                  metrics=['a', 'b', 'c'], arms=['arm', 'x', 'y'], paired_change='describe',
                                  metric_pairs=[['a', 'b'], ['c', 'b']]),
             [dict(metric_pairs=[]), dict(metric_pairs=[['a', 'a']]), dict(metric_pairs=[['b']]),
              dict(metric_pairs=[['a', 'b']]*2), dict(metrics=list(map(str, range(17)))),
              dict(metric_pairs=[['a', str(i)] for i in range(17)])]),
            ('switches', dict(pair, arms=['arm', 'x', 'y'], factors=['a', 'b'], anchor=0, majority='increase'),
             [dict(factors=['a', 'a']), dict(anchor=True), dict(majority='both')]),
            ('products', dict(directory='a', other_directory='b', check_weights='numpy'),
             [dict(check_weights='exact'), dict(limit=10001)]),
            ('seed_metrics', dict(project='project', directory='outputs', benchmark='score',
                                  metrics=['before', 'after'], arms=['arm', 'x'], paired_change='within-arm',
                                  case_subset=dict(prefix='base-', paired_prefix='fast-', count=3)),
             [dict(case_subset=dict(prefix='base-', paired_prefix='', count=3)),
              dict(arms=['arm', 'x', 'y'], paired_change='describe')]),
            ('weights', dict(weights, engine='exact', select_layers=['w']),
             [dict(select_layers=['w', 'w']), dict(engine='unknown')]),
            ('products', dict(directory='a', other_directory='b', expect_inventory='a'*64,
                              expect_other_inventory='b'*64),
             [dict(expect_inventory='bad'), dict(expect_other_inventory='b'*64+'\n')]),
            ('products', dict(directory='a', other_directory='b'),
             [dict(expect_inventory='a'*64), dict(expect_other_inventory='b'*64)]),
            ('weights', dict(weights, expect_inventory='a'*64),
             [dict(expect_other_inventory='b'*64), dict(other_directory='b')]),
            ('weights', dict(weights, other_directory='b', expect_inventory='a'*64, expect_other_inventory='b'*64),
             [dict(expect_inventory='bad'), dict(expect_other_inventory='bad')]),
        ):
            with self.subTest(reader=reader):
                schema = offline['compare_saved_' + reader]['arguments']
                Draft202012Validator.check_schema(schema)
                validator = Draft202012Validator(schema)
                validator.validate(valid)
                for change in invalid:
                    self.assertFalse(validator.is_valid(valid | change), change)

    def test_capabilities_discover_public_readers_without_changing_managed_operations(self):
        from tuldok_project import operations, saved_comparison_refusal
        capabilities = v1.capabilities()
        self.assertEqual(capabilities['version'], 1)
        self.assertEqual(set(capabilities['operations']), {op.name for op in operations.OPERATIONS})
        offline = capabilities['offline_evidence']
        self.assertFalse(offline['requires_database'])
        self.assertFalse(offline['mutation'])
        self.assertFalse(offline['scientific_verification'])
        self.assertEqual(offline['next_actions'], saved_comparison_refusal.actions())
        import inspect
        for name in ('compare_saved_evidence', 'check_saved_evidence', 'check_saved_evidence_note', 'read_case_context'):
            spec = offline[name]
            self.assertEqual(spec['python'], 'v1.' + name)
            self.assertEqual(set(spec['arguments']['required']), set(inspect.signature(getattr(v1, name)).parameters))
        self.assertEqual(offline['check_saved_evidence_note']['cli'], 'tu compare-saved-evidence --from-review-note')
        self.assertEqual(offline['check_saved_evidence_note']['result_keys'], offline['check_saved_evidence']['result_keys'])
        offline['next_actions'].clear()
        self.assertIn('unknown-commit', v1.capabilities()['offline_evidence']['next_actions'])
        offline['compare_saved_evidence']['result_keys'].clear()
        self.assertIn('format', offline['check_saved_evidence']['result_keys'])
        run = subprocess.run([sys.executable, '-B', '-c', GUARD, 'api', 'capabilities',
                              str(self.project), '{}'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('offline_evidence', json.loads(run.stdout))
