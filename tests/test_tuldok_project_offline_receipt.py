"""Read a synthetic existing-format handoff without a PostgreSQL driver or product store."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import hashlib
import importlib.util
from io import StringIO
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import tuldok_project
from tuldok_project import folder, replay, v1
from tuldok_project import __main__ as cli

ROOT = Path(__file__).resolve().parents[1]

# This is an authored fixture, not a retained scientific observation. The declared
# final count is deliberately separate from validation, and has not been measured.
def receipt():
    return dict(format='tuldok_replay_v1', project='a' * 32,
                validation=['benchmarks/validation'], final=['benchmarks/final'],
                validation_inputs='1' * 64, all_inputs='2' * 64,
                runs={f'benchmarks/{name}#spatial': dict(run=run * 32, commit='c' * 40,
                      files={'results': 'd' * 64}) for name, run in [('validation', 'e'), ('final', 'f')]},
                counts=[dict(benchmark='final', subject='spatial', metric='error', above=0.01,
                             count=29, cases=32)])


def markdown(saved):
    return '\n'.join(['# Synthetic finding', 'Prose claims 29/32; review this prose separately.', '',
                      *replay._count_table(saved), '', replay.block(replay.FENCE, saved)])


# Fail on attempted driver import even where psycopg is installed. This is not a
# fake driver: the positive control proves the dependency is genuinely unavailable.
GUARD = r'''
import importlib.abc, json, socket, subprocess, sys
attempted_drivers = []
class UnavailableDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] == 'psycopg':
            attempted_drivers.append(fullname)
            raise ModuleNotFoundError('Driver deliberately unavailable', name=fullname)
sys.meta_path.insert(0, UnavailableDriver())
try:
    import psycopg
except ModuleNotFoundError as error:
    assert error.name == 'psycopg'
else:
    raise AssertionError('The unavailable-driver positive control did not run')
assert attempted_drivers == ['psycopg']
attempted_drivers.clear()
def refused(*args, **kwargs):
    raise AssertionError('A receipt summary must not run a process or connect to a service')
socket.socket.connect = refused
subprocess.Popen = refused
from tuldok_project import v1
if sys.argv[1] == 'api':
    try:
        result = v1.read_receipt(sys.argv[2], sys.argv[3])
    except v1.Error as error:
        print(json.dumps(dict(code=error.code, message=str(error))))
        status = 1
    else:
        print(json.dumps(result, sort_keys=True))
        status = 0
else:
    from tuldok_project.__main__ import main
    status = main(['resume', sys.argv[2], sys.argv[3], '--summary', *sys.argv[4:]])
assert not any(name == 'psycopg' or name.startswith('psycopg.') for name in sys.modules)
assert not attempted_drivers
assert 'tuldok_project.store' not in sys.modules
assert 'tuldok_project.builds' not in sys.modules
sys.exit(status)
'''


class OfflineReceipt(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.project = self.root / 'project'
        self.project.mkdir()
        self.manifest = self.project / 'tuldok.json'
        self.manifest.write_text(json.dumps(dict(format='tuldok_project_v1', id='a' * 32,
                                                  name='Synthetic offline handoff')))
        self.note = self.root / 'HANDOFF.md'
        self.note.write_text(markdown(receipt()))

    def invoke(self, mode, *extra, project=None, note=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith('TULDOK_')}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, '-B', '-c', GUARD, mode,
                               str(project or self.project), str(note or self.note), *extra],
                              env=env, cwd=self.root, text=True, capture_output=True)

    def accepted(self):
        api = self.invoke('api')
        cli = self.invoke('cli', '--json')
        self.assertEqual(api.returncode, 0, api.stderr)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(api.stdout), json.loads(cli.stdout))
        return json.loads(api.stdout)

    def refused(self):
        api = self.invoke('api')
        cli = self.invoke('cli', '--json')
        self.assertEqual((api.returncode, cli.returncode), (1, 1), api.stderr + cli.stderr)
        error = json.loads(api.stdout)
        self.assertEqual(error['code'], 'invalid')
        self.assertIn(error['message'], cli.stderr)
        self.assertEqual(cli.stdout, '')
        self.assertNotIn('Traceback', api.stderr + cli.stderr)
        return error

    def test_driver_free_python_and_cli_agree_without_verifying_final_counts(self):
        before = {p: p.read_bytes() for p in (self.manifest, self.note)}
        result = self.accepted()
        self.assertEqual(result['state'], 'unchecked')
        self.assertEqual(result['counts'], receipt()['counts'])
        self.assertEqual(result['final'], ['benchmarks/final'])
        self.assertEqual(result['sha256'], hashlib.sha256(self.note.read_bytes()).hexdigest())
        self.assertNotIn('count_checks', result)
        text = self.invoke('cli')
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('Unchecked count', text.stdout)
        self.assertIn('recorded 29/32', text.stdout)
        self.assertIn('A validation match leaves final unchecked', text.stdout)
        self.assertIn('No plan or comparison was run', text.stdout)
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        self.assertEqual(set(self.root.iterdir()), {self.project, self.note})
        self.assertEqual(set(self.project.iterdir()), {self.manifest})

    def test_marked_table_tampering_is_refused_for_each_selected_field(self):
        original = self.note.read_text()
        for before, after in [('| 29/32 |', '| 28/32 |'), ('| 29/32 |', '| 29/33 |'),
                              ('| 0.01 |', '| 0.02 |'), ('| Final |', '| Validation |'),
                              ('`spatial`', '`temporal`'), ('`error`', '`cost`'),
                              ('`final`', '`validation`')]:
            with self.subTest(field=before):
                # Only change the marked projection; the original receipt remains intact.
                self.note.write_text(original.replace(before, after))
                self.assertIn('count table', self.refused()['message'])

    def test_duplicate_and_unclosed_tables_refuse_but_legacy_json_still_reads(self):
        original = self.note.read_text()
        table = '\n'.join(replay._count_table(receipt()))
        for damaged in (original + '\n' + table,
                        original.replace(replay.COUNT_END, ''),
                        original.replace(replay.COUNT_START, '')):
            self.note.write_text(damaged)
            self.assertIn('count table', self.refused()['message'])
        saved = receipt()
        saved.pop('counts')
        self.note.write_text(json.dumps(saved))
        self.assertNotIn('counts', self.accepted())
        self.note.write_text(replay.block(replay.FENCE, saved))
        self.assertEqual(self.accepted()['state'], 'unchecked')

    def test_prose_is_not_certified_and_consistent_edits_are_still_unchecked(self):
        original = self.accepted()
        self.note.write_text(self.note.read_text().replace('Prose claims 29/32', 'Prose claims 28/32'))
        updated = self.accepted()
        self.assertEqual(updated['counts'], original['counts'])
        self.assertNotEqual(updated['sha256'], original['sha256'])
        # Consistently changing receipt and projection is a new unverified claim,
        # not tampering that this syntax/consistency-only inspection can detect.
        saved = receipt()
        saved['counts'][0]['count'] = 28
        self.note.write_text(markdown(saved))
        self.assertEqual(self.accepted()['counts'][0]['count'], 28)
        self.assertEqual(self.accepted()['state'], 'unchecked')

    def test_invalid_and_unsafe_inputs_share_existing_refusals(self):
        for value in ('broken', '{}', json.dumps(dict(receipt(), project='foreign')), 'x' * 262145):
            with self.subTest(value=value[:20]):
                self.note.write_text(value)
                self.refused()
        self.note.write_text(markdown(receipt()))
        alias = self.root / 'alias.md'
        alias.symlink_to(self.note)
        for mode in ('api', 'cli'):
            result = self.invoke(mode, note=alias)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn('Traceback', result.stderr)
        self.manifest.write_text('{}')
        self.assertIn('valid tuldok.json', self.refused()['message'])

    def test_summary_cannot_be_combined_with_execution_or_final_verification(self):
        for flags in (['--build'], ['--include-final'], ['--env', 'DATA=secret']):
            result = self.invoke('cli', *flags)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('Use --summary alone', result.stderr)
            self.assertEqual(result.stdout, '')

    def test_require_final_match_refuses_invalid_scope_before_profile_or_receipt(self):
        cases = [(), ('--include-final', '--summary'), ('--include-final', '--build'),
                 ('--include-final', '--yes'), ('--include-final', '--connect', 'CPU=/synthetic/python'),
                 ('--include-final', '--env', 'DATA=private'), ('--include-final', '--followup', '1'),
                 ('--include-final', '--view'), ('--include-final', '--view-if-present')]
        for flags in cases:
            with (self.subTest(flags=flags), patch.object(cli, '_database_command') as profile,
                  patch.object(cli, '_read_receipt') as read, redirect_stdout(StringIO()) as out,
                  redirect_stderr(StringIO()) as err):
                status = cli.main(['resume', str(self.project), str(self.note), '--require-final-match', *flags])
                self.assertEqual(status, 2)
                self.assertEqual(out.getvalue(), '')
                self.assertIn('Use --require-final-match with --include-final for inspection only.', err.getvalue())
                profile.assert_not_called()
                read.assert_not_called()
        for spelling in ('--r', '--re', '--rep', '--report'):
            options = cli._parser().parse_args(['resume', 'PROJECT', 'RECEIPT', spelling])
            self.assertTrue(options.report)
            self.assertFalse(options.require_final_match)
        parser = cli._parser()
        self.assertTrue(parser.parse_args(['resume', 'PROJECT', 'RECEIPT', '--r', '--report']).report)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as refused:
            parser.parse_args(['resume', 'PROJECT', 'RECEIPT', '--re', '--view'])
        self.assertEqual(refused.exception.code, 2)
        with redirect_stdout(StringIO()) as help_text, self.assertRaises(SystemExit) as helped:
            cli.main(['resume', '--help'])
        self.assertEqual(helped.exception.code, 0)
        self.assertRegex(help_text.getvalue(), r'--report +inspect a paired decision')
        self.assertNotIn('--report, --r', help_text.getvalue())

    def test_require_final_match_preserves_existing_unconfigured_refusal(self):
        for mode in ((), ('--json',)):
            outcomes = []
            for strict in ((), ('--require-final-match',)):
                with (patch.dict(os.environ, {}, clear=True), redirect_stdout(StringIO()) as out,
                      redirect_stderr(StringIO()) as err):
                    status = cli.main(['resume', str(self.project), str(self.note), '--include-final', *mode, *strict])
                outcomes.append((status, out.getvalue(), err.getvalue()))
            self.assertEqual(outcomes[0], outcomes[1])
            self.assertEqual(outcomes[1][:2], (2, ''))
            self.assertIn('No database is set', outcomes[1][2])

    def test_require_final_match_uses_existing_comparison_and_changes_only_exit_status(self):
        for kind, coverage, legacy_status, strict_status in (
            ('match', 'matched', 0, 0), ('no-counts', 'matched', 0, 0),
            ('undeclared', 'undeclared', 0, 1), ('partial', 'omitted', 0, 1),
            ('unchecked', 'unchecked', 0, 1), ('file-mismatch', 'different', 1, 1),
            ('validation-mismatch', 'matched', 1, 1),
            ('count-mismatch', 'matched', 1, 1), ('count-unchecked', 'matched', 0, 1),
        ):
            for mode in ((), ('--json',)):
                with self.subTest(kind=kind, mode=mode):
                    old = self.guarded_final_match(kind, mode, strict=False)
                    new = self.guarded_final_match(kind, mode, strict=True)
                    self.assertEqual((old[0], new[0]), (legacy_status, strict_status))
                    self.assertEqual(old[1:], new[1:])
                    if mode:
                        self.assertEqual(json.loads(new[1])['coverage']['final'], coverage)

    def guarded_final_match(self, kind, mode, *, strict):
        """Use real receipt/file comparison and CLI rendering with inert local stores."""
        saved = receipt()
        if kind == 'undeclared':
            saved['final'] = []
            saved['all_inputs'] = saved['validation_inputs']
            saved['runs'].pop('benchmarks/final#spatial')
        if kind in ('undeclared', 'no-counts'):
            saved.pop('counts')
        raw_note = json.dumps(saved).encode('utf-8')
        self.note.write_bytes(raw_note)
        targets = saved['validation'] + ([] if kind == 'partial' else saved['final'])
        expected = {key: set(row['files']) for key, row in saved['runs'].items()
                    if key.split('#')[0] in targets}
        changed = {'file-mismatch': 'benchmarks/final#spatial',
                   'validation-mismatch': 'benchmarks/validation#spatial'}.get(kind)
        files = [dict(target=key.split('#')[0], subject='spatial', name='results', comparison='bytes',
                      run=row['run'], commit=row['commit'], path='synthetic-result.json',
                      sha256='9' * 64 if key == changed else row['files']['results'])
                 for key, row in saved['runs'].items() if key in expected]
        missing = int(kind == 'unchecked')
        plan = dict(targets=targets, steps=[], notes=[], counts={'build': missing}, buildable=True, blocked_targets=[],
                    gpu_steps=0, disk_gb=0, disk_unknown=missing, wall_hours=0, wall_unknown=missing)
        review = SimpleNamespace(plan=plan, selected_inputs=saved['all_inputs'], expected=expected, inspection=object())

        def forbidden(*args, **kwargs):
            raise AssertionError('Receipt inspection must not launch or connect.')

        @contextmanager
        def opened(*args, **kwargs):
            yield None

        def inspect(project, raw, include_final, **options):
            self.assertTrue(include_final)
            return replay._check_receipt(review, replay.read_receipt(saved['project'], raw), include_final, {})

        builds, assessment = ModuleType('tuldok_project.builds'), ModuleType('tuldok_project.assessment')
        builds.opened, builds.execute = opened, forbidden
        measured = [] if kind == 'count-unchecked' else [dict(count=28 if kind == 'count-mismatch' else 29, cases=32)]
        assessment.reviewed = lambda *_: ([], measured)
        flags = ('--require-final-match',) if strict else ()
        with (patch.object(cli, '_database_command', side_effect=lambda args: cli._comparison(args, 'synthetic')),
              patch.object(cli, '_read_receipt', wraps=cli._read_receipt) as read,
              patch.object(replay, 'resume', side_effect=inspect) as checked,
              patch.object(replay, '_files', return_value=({}, files)),
              patch.object(tuldok_project, 'builds', builds, create=True),
              patch.object(tuldok_project, 'assessment', assessment, create=True),
              patch.object(socket.socket, 'connect', forbidden), patch.object(subprocess, 'Popen', forbidden),
              redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err):
            status = cli.main(['resume', str(self.project), str(self.note), '--include-final', *mode, *flags])
        self.assertEqual(read.call_count, 1)
        self.assertEqual(checked.call_count, 1)
        self.assertEqual(self.note.read_bytes(), raw_note)
        return status, out.getvalue(), err.getvalue()

    def test_fresh_clone_keeps_the_same_recorded_evidence_without_runtime(self):
        def git(*args):
            return subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Tuldok Tests',
                                   '-c', 'user.email=tuldok-tests@example.invalid', *args],
                                  check=True, capture_output=True, text=True)
        git('init', '-q')
        git('add', 'project/tuldok.json', 'HANDOFF.md')
        git('commit', '-qm', 'Record synthetic existing-format handoff')
        clone = self.root / 'recipient'
        git('clone', '--quiet', '--no-local', str(self.root), str(clone))
        result = self.invoke('api', project=clone / 'project', note=clone / 'HANDOFF.md')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), v1.read_receipt(self.project, self.note))

    @unittest.skipUnless(importlib.util.find_spec('psycopg'), 'configured driver not installed')
    def test_configured_store_reexports_the_same_error_and_manifest_reader(self):
        from tuldok_project import store
        self.assertIs(store.ProjectError, v1.Error)
        self.assertIs(store._read_project_file, folder.read_project_file)
        self.assertEqual(store._read_project_file(self.project), folder.read_project_file(self.project))
        error = v1.Error('Kept error', 'invalid', problems=['p'], references=['r'], files=['f'])
        self.assertIsInstance(error, store.ProjectError)
        self.assertEqual((error.code, error.problems, error.references, error.files),
                         ('invalid', ['p'], ['r'], ['f']))
