from contextlib import nullcontext, redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tuldok_project import check, dependencies, documents, folder, scripts, v1
from tuldok_project.__main__ import _parser, _read_script_preview, _script, main


ROOT = Path(__file__).resolve().parents[1]
GUARD = r'''
import importlib.abc, json, socket, subprocess, sys
attempts=[]
class NoClient(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, *args):
        if fullname.split('.')[0] in {'psycopg', 'psycopg2'}:
            attempts.append(fullname)
            raise ModuleNotFoundError('no client', name=fullname)
sys.meta_path.insert(0, NoClient())
try:
    import psycopg
except ModuleNotFoundError as e:
    assert e.name == 'psycopg'
else:
    raise AssertionError('driver guard broken')
attempts.clear()
def forbidden(*args, **kwargs):
    raise AssertionError('preview opened a socket or started a process')
socket.socket.connect = subprocess.Popen = forbidden
mode, encoded = sys.argv[1:]
args = json.loads(encoded)
if mode == 'api':
    from tuldok_project import v1
    try:
        print(json.dumps(v1.preview_script(**args)))
    except v1.Error as e:
        print(json.dumps(dict(code=e.code, problems=[p.as_dict() for p in e.problems])))
        status = 1
    else:
        status = 0
else:
    from tuldok_project.__main__ import main
    status = main(args)
assert not attempts
assert not {'tuldok_project.store', 'tuldok_project.builds', 'tuldok_project.service'} & sys.modules.keys()
sys.exit(status)
'''


class ScriptPreviewTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / 'fit.py').write_text('raise AssertionError("Do not execute")\n')
        self.command = ['python', '-u', 'fit.py', '{output}', '--label', 'a b', '--offset', '-0.5']
        self.preview = ['script', '--preview', '--stdlib', '--seconds', '90', '--output', 'cases=cases.csv',
                        'project', 'baseline', '--', *self.command]
        self.selection = dict(directory='project', name='baseline', command=self.command,
                              outputs={'cases': 'cases.csv'}, packages={}, seconds=90)

    def guarded(self, mode, arguments, *, input=None):
        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1',
                   TULDOK_DATABASE_URL='must not be read', DATA='must not be read', NEEDS_PIN='must not be read')
        return subprocess.run([sys.executable, '-B', '-c', GUARD, mode, json.dumps(arguments)],
                              cwd=self.root, env=env, input=input, capture_output=True, text=True)

    def inventory(self):
        return {p.relative_to(self.root).as_posix(): None if p.is_dir() else p.read_bytes()
                for p in self.root.rglob('*')}

    def test_preview_equivalent_with_no_client_or_writes(self):
        before = self.inventory()
        cli = self.guarded('cli', self.preview)
        api = self.guarded('api', self.selection)
        self.assertEqual((cli.returncode, cli.stderr, api.returncode, api.stderr), (0, '', 0, ''))
        draft = json.loads(cli.stdout)
        self.assertEqual(draft, json.loads(api.stdout))
        self.assertEqual(draft['state'], 'declaration-only')
        self.assertEqual(draft['definition']['run']['command'], self.command)
        self.assertEqual(draft['definition']['run']['resources']['wall_hours'], .025)
        self.assertEqual(draft['definition']['run']['sources'], ['fit.py'])
        self.assertEqual(draft['environment_request']['packages'], {})
        self.assertEqual(self.inventory(), before)
        self.assertFalse((self.root / 'project').exists())
        self.assertEqual(v1.capabilities()['script_preview']['result_keys'], list(draft))

    def test_bound_preview_pinpoints_local_entry_without_checking_installed_modules(self):
        v1.initialize(self.root / 'project', 'Local entry source review')
        before = self.inventory()
        message = 'Cannot resolve a regular local Python entry. Review the path and flags.'
        detail = ('Choose a project-local Python script or -m module under the code root and review '
                  'the interpreter flags. Installed modules are not checked here.')
        for command, index in (
                (['python', '-m', 'unittest', 'discover', '-s', '.', '-p', 'test_*.py'], 2),
                (['python', '-B', '-X', 'dev', '-m', 'missing_fixture_module', '--label', 'a b'], 5),
                (['python', '-Bmmissing_fixture_module', '--offset', '-0.5'], 1),
                (['python', '-u', 'missing-fixture.py', '{output}'], 2)):
            with self.subTest(command=command):
                opts = dict(self.selection, command=command, sources=['fit.py'])
                expected = {'severity': 'error', 'path': 'steps/baseline.json',
                            'pointer': f'/run/command/{index}', 'message': detail}
                cli_args = [*self.preview[:2], '--source', 'fit.py', *self.preview[2:10], *command]
                for for_save in (False, True):
                    api = self.guarded('api', dict(opts, for_save=for_save))
                    cli = self.guarded('cli', [*cli_args[:2], '--for-save', *cli_args[2:]] if for_save else cli_args)
                    self.assertEqual((api.returncode, api.stderr, cli.returncode, cli.stdout), (1, '', 1, ''))
                    self.assertEqual(json.loads(api.stdout), {'code': 'invalid',
                                                            'problems': [expected] if for_save else []})
                    lines = [message]
                    if for_save:
                        lines.append(f'error  steps/baseline.json  /run/command/{index}  {detail}')
                    self.assertEqual(cli.stderr.splitlines(), lines)
        self.assertEqual(self.inventory(), before)

    def test_bound_preview_preserves_module_argv_and_omits_pointer_without_entry_token(self):
        v1.initialize(self.root / 'project', 'Local entry source review')
        (self.root / 'pkg.py').write_text('raise AssertionError("Do not import")\n')
        before = self.inventory()
        cli_flags = [*self.preview[:2], '--for-save', *self.preview[2:10]]
        for command in (['python', '-B', '-X', 'dev', '-m', 'pkg', '--label', 'a b'],
                        ['python', '-Bmpkg', '--offset', '-0.5']):
            with self.subTest(command=command):
                cli = self.guarded('cli', [*cli_flags, *command])
                api = self.guarded('api', dict(self.selection, command=command, for_save=True))
                self.assertEqual((cli.returncode, cli.stderr, api.returncode, api.stderr), (0, '', 0, ''))
                draft = json.loads(cli.stdout)
                self.assertEqual(json.loads(api.stdout), draft)
                self.assertEqual(draft['state'], 'declaration-only')
                self.assertEqual(draft['definition']['run']['command'], command)
                self.assertEqual(draft['definition']['run']['sources'], ['pkg.py'])
        for command, message in (
                (['python', '-m'], 'Cannot resolve a regular local Python entry. Review the path and flags.'),
                (['python', '-B'], 'Choose a local Python script or -m module.')):
            with self.subTest(command=command):
                cli = self.guarded('cli', [*cli_flags, *command])
                api = self.guarded('api', dict(self.selection, command=command, for_save=True))
                self.assertEqual((cli.returncode, cli.stdout, cli.stderr, api.returncode, api.stderr),
                                 (1, '', message + '\n', 1, ''))
                self.assertEqual(json.loads(api.stdout), {'code': 'invalid', 'problems': []})
        self.assertEqual(self.inventory(), before)

    def test_command_separator_only_consumes_the_first_double_dash(self):
        parser = _parser()
        command = ['python', 'fit.py', '--', '--help', '', '--', '--output', 'a b']
        options = ['--stdlib', '--output', 'cases=cases.csv']
        for prefix in (['sources', '.'], ['script', *options, 'project', 'baseline'],
                       ['trial', *options, 'project', 'baseline']):
            with self.subTest(prefix=prefix):
                words = [*prefix, '--', *command]
                self.assertEqual(parser.parse_args(words).argv, command)
                self.assertEqual(words, [*prefix, '--', *command])
        # The option terminator can also precede a positional that starts with a dash.
        args = parser.parse_args(['trial', *options, '--', '-project', 'baseline', *command])
        self.assertEqual((args.folder, args.name, args.argv), ('-project', 'baseline', command))
        literal = [*command, '__tuldok_double_dash__']
        args = parser.parse_args(['sources', '--', '--', *literal])
        self.assertEqual((args.code_root, args.argv), ('--', literal))

    def test_interpreter_exit_options_never_imply_a_local_source(self):
        v1.initialize(self.root / 'project', 'Review ordinary Python argv')
        (self.root / '-V').write_text('raise AssertionError("Never execute")')
        before = self.inventory()
        cli_flags = self.preview[:10]

        for flag in ('-V', '-VV', '-BvV', '-h', '-?', '--version',
                     '--help', '--help-env', '--help-xoptions', '--help-all'):
            with self.subTest(option=flag):
                command = ['python', flag, 'fit.py', '{output}', '{env.DATA}']
                review = self.guarded('cli', ['sources', '.', '--', *command])
                self.assertEqual((review.returncode, review.stdout, review.stderr),
                                 (1, '', 'Choose a local Python script or -m module.\n'))
                refused = self.guarded('cli', [*cli_flags, *command])
                self.assertEqual((refused.returncode, refused.stdout, refused.stderr),
                                 (1, '', 'Choose a local Python script or -m module.\n'))
                self.assertEqual(list(dependencies.command_files(command, self.root)), [])
                self.assertEqual(documents.local_arguments(command), [])
        for command in (['python', '--help', '-m', 'fit'], ['python', '--version', 'fit.py']):
            with self.subTest(command=command):
                api = self.guarded('api', dict(self.selection, command=command, for_save=True))
                self.assertEqual((api.returncode, api.stderr, json.loads(api.stdout)),
                                 (1, '', {'code': 'invalid', 'problems': []}))
                with self.assertRaises(v1.Error) as refused:
                    v1.sources(self.root, command)
                self.assertEqual(refused.exception.code, 'invalid')

        for command, source in (
                (['python', 'fit.py', '--version', '-h', '-V', '--help-env', '', '{output}'], 'fit.py'),
                (['python', 'fit.py', '--', '--help', '', '--', '{output}'], 'fit.py'),
                (['python', '-Bmfit', '--help-all', '-V', ''], 'fit.py'),
                (['python', '--', '-V', '--help', '', '{output}'], '-V'),
                (['python', '-Wignore:V', '-X', 'V', 'fit.py', '-VV'], 'fit.py')):
            with self.subTest(command=command):
                args = [*cli_flags[:2], '--for-save', *cli_flags[2:], *command]
                local = self.guarded('cli', args)
                api = self.guarded('api', dict(self.selection, command=command, for_save=True))
                self.assertEqual((local.returncode, local.stderr, api.returncode, api.stderr), (0, '', 0, ''))
                draft = json.loads(local.stdout)
                self.assertEqual(draft, json.loads(api.stdout))
                self.assertEqual(draft['definition']['run']['command'], command)
                self.assertEqual(draft['definition']['run']['sources'], [source])
                self.assertEqual(list(dependencies.command_files(command, self.root)), [source])
                self.assertEqual(v1.sources(self.root, command)['sources'], [source])
        self.assertEqual(self.inventory(), before)

    def test_python3_source_review_has_actionable_managed_preview_refusal(self):
        v1.initialize(self.root / 'project', 'Python adoption')
        command = ['python3', *self.command[1:]]
        reviewed = self.guarded('cli', ['sources', '.', '--', *command])
        self.assertEqual((reviewed.returncode, reviewed.stderr), (0, ''))
        review = self.root / 'sources.json'
        review.write_text(reviewed.stdout)
        before = self.inventory()
        flags = ['script', '--preview', '--for-save', '--stdlib', '--sources-from', review.name,
                 '--output', 'cases=cases.csv', 'project', 'baseline', '--']
        refused = self.guarded('cli', [*flags, *command])
        self.assertEqual((refused.returncode, refused.stdout), (1, ''))
        self.assertEqual(refused.stderr.splitlines(), [
            'Supply an argument array beginning with python.',
            'Source review accepts python3 without choosing an interpreter. For this managed preview, '
            'use python as the first argument and keep the script and its arguments unchanged.',
        ])
        api = self.guarded('api', dict(self.selection, command=command))
        self.assertEqual((api.returncode, api.stderr, json.loads(api.stdout)),
                         (1, '', {'code': 'invalid', 'problems': []}))
        normalized = self.guarded('cli', [*flags, *self.command])
        self.assertEqual((normalized.returncode, normalized.stderr), (0, ''))
        self.assertEqual(json.loads(normalized.stdout)['definition']['run']['command'], self.command)
        unsupported = self.guarded('cli', [*flags, 'python3.12', *self.command[1:]])
        self.assertEqual((unsupported.returncode, unsupported.stdout, unsupported.stderr),
                         (1, '', 'Supply an argument array beginning with python.\n'))
        unrelated = self.guarded('cli', [*flags[:-3], 'project', 'INVALID', '--', *command])
        self.assertEqual((unrelated.returncode, unrelated.stdout, unrelated.stderr),
                         (1, '', 'Use a short lowercase script and environment name.\n'))
        self.assertEqual(self.inventory(), before)

    def test_missing_reviewed_sources_recover_from_configured_code_root(self):
        code = self.root / 'research-code'
        nested = code / 'study'
        nested.mkdir(parents=True)
        (nested / 'fit.py').write_text('import loss_helper\nraise AssertionError("Do not execute")\n')
        (nested / 'loss_helper.py').write_text('raise AssertionError("Do not import")\n')
        v1.initialize(self.root / 'project', 'Ordinary nested research', code_root='../research-code')
        tail = ['project', 'baseline', '--', 'python', 'study/fit.py', '{output}']
        options = ['script', '--preview', '--for-save', '--stdlib', '--output', 'cases=cases.csv']
        advice = ('From the project code root (see code_root in tuldok.json if configured), '
                  'rerun tu sources . -- <same command>, review the new list, and retry with --sources-from.')

        def capture(name, result, expected):
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            self.assertEqual(json.loads(result.stdout)['sources'], expected)
            (self.root / name).write_text(result.stdout)

        capture('nested.json', self.guarded('cli', ['sources', 'research-code/study',
                                                     '--', 'python', 'fit.py', '{output}']),
                ['fit.py', 'loss_helper.py'])
        capture('root.json', self.guarded('cli', ['sources', 'research-code', '--', *tail[3:]]),
                ['study/fit.py', 'study/loss_helper.py'])
        (code / 'outside.py').symlink_to(self.root / 'fit.py')
        (self.root / 'unsafe.json').write_text(json.dumps({'sources': ['outside.py', '../fit.py']}))
        before = self.inventory()

        refused = self.guarded('cli', [*options, '--sources-from', 'nested.json', *tail])
        self.assertEqual((refused.returncode, refused.stdout), (1, ''))
        api = self.guarded('api', dict(self.selection, command=tail[3:],
                                       sources=['fit.py', 'loss_helper.py'], for_save=True))
        result = json.loads(api.stdout)
        self.assertEqual((api.returncode, api.stderr, result['code']), (1, '', 'invalid'))
        self.assertEqual([p['pointer'] for p in result['problems']], ['/run/sources/1', '/run/sources/2'])
        self.assertEqual(refused.stderr.splitlines(), [
            'Review the command declaration.',
            *[f"{p['severity']}  {p['path']}  {p['pointer']}  {p['message']}" for p in result['problems']],
            advice,
        ])
        with_stdin = self.guarded('cli', [*options, '--sources-from', '-', *tail],
                                  input=(self.root / 'nested.json').read_text())
        self.assertEqual((with_stdin.returncode, with_stdin.stdout, with_stdin.stderr),
                         (refused.returncode, refused.stdout, refused.stderr))
        recovered = self.guarded('cli', [*options, '--sources-from', 'root.json', *tail])
        self.assertEqual((recovered.returncode, recovered.stderr), (0, ''))
        draft = json.loads(recovered.stdout)
        self.assertEqual(draft['definition']['run']['sources'], ['study/fit.py', 'study/loss_helper.py'])
        self.assertEqual(draft['definition']['run']['command'], tail[3:])
        self.assertNotIn(str(code), refused.stderr)

        for extra in (['--source', 'missing.py'],
                      ['--sources-from', 'root.json', '--source', 'missing.py'],
                      ['--sources-from', 'unsafe.json']):
            with self.subTest(extra=extra):
                other = self.guarded('cli', [*options, *extra, *tail])
                self.assertEqual((other.returncode, other.stdout), (1, ''))
                self.assertIn('/run/sources/', other.stderr)
                self.assertNotIn(advice, other.stderr)
        self.assertEqual(self.inventory(), before)

    def test_nested_resolved_adjacent_config_moves_from_source_review_to_saveable_preview(self):
        tools = self.root / 'src' / 'rowtask'
        tools.mkdir(parents=True)
        config = 'src/rowtask/settings.json'
        (tools / 'settings.json').write_text('{"threshold":0.5}\n')
        (tools / 'score.py').write_text(
            'def accuracy(rows, t):\n'
            '    return sum((float(r["signal"]) >= t) == (r["truth"] == "true") for r in rows) / len(rows)\n')
        (tools / 'fit.py').write_text(
            'import argparse, csv, json\nfrom pathlib import Path\nfrom score import accuracy\n'
            'SETTINGS = Path(__file__).resolve().parent / "settings.json"\n'
            'p = argparse.ArgumentParser()\np.add_argument("--data"); p.add_argument("--out")\na = p.parse_args()\n'
            'with open(a.data) as data:\n    rows = list(csv.DictReader(data))\n'
            'score = accuracy(rows, json.loads(SETTINGS.read_text())["threshold"])\n'
            'Path(a.out).write_text("metric,value\\naccuracy," + str(score) + "\\n")\n')
        private = self.root / 'private.csv'
        private.write_text('signal,truth\n0.0,false\n1.0,true\n')
        v1.initialize(self.root / 'project', 'Ordinary nested research')
        command = ['python', 'src/rowtask/fit.py', '--data', '{env.DATA}', '--out', '{output}/scores.csv']
        listed = self.guarded('cli', ['sources', '.', '--', *command])
        self.assertEqual((listed.returncode, listed.stderr), (0, ''))
        reviewed = json.loads(listed.stdout)
        expected = ['src/rowtask/fit.py', 'src/rowtask/score.py', config]
        self.assertEqual(reviewed['sources'], expected)
        reviewed_path = self.root / 'sources.json'
        reviewed_path.write_text(listed.stdout)
        before = self.inventory()
        options = ['--preview', '--for-save', '--stdlib', '--output', 'scores=scores.csv',
                   '--pin-local-file', 'DATA', private.name]
        tail = ['project', 'baseline', '--', *command]
        automatic = self.guarded('cli', ['script', *options, '--sources-from', reviewed_path.name, *tail])
        manual = self.guarded('cli', ['script', *options, '--source', expected[1], '--source', config, *tail])
        self.assertEqual((automatic.returncode, automatic.stderr, manual.returncode, manual.stderr), (0, '', 0, ''))
        self.assertEqual(automatic.stdout, manual.stdout)
        self.assertNotIn(private.name, automatic.stdout)
        saved = json.loads(automatic.stdout)
        self.assertEqual(saved['definition']['run']['sources'], expected)
        self.assertEqual(saved['definition']['run']['command'], command)
        self.assertEqual(saved['definition']['run']['local_inputs']['DATA'],
                         'file:' + hashlib.sha256(private.read_bytes()).hexdigest())
        self.assertEqual(self.inventory(), before)
        self.assertFalse((self.root / 'project' / 'steps').exists())

    def test_file_pin_help_and_preview_use_manifest_code_root(self):
        code = self.root / 'research-code'
        code.mkdir()
        (code / 'fit.py').write_bytes((self.root / 'fit.py').read_bytes())
        fixture = code / 'private fixture.csv'
        fixture.write_bytes(b'synthetic private fixture')
        v1.initialize(self.root / 'project', 'Separate code root', code_root='../research-code')
        before = self.inventory()
        help_text = self.guarded('cli', ['script', '--help'])
        self.assertEqual((help_text.returncode, help_text.stderr), (0, ''))
        rendered = ' '.join(help_text.stdout.split())
        self.assertIn('--pin-local-file NAME CODE_ROOT_RELATIVE_FILE', rendered)
        self.assertNotIn('PROJECT_RELATIVE_FILE', rendered)
        self.assertIn("relative to code_root in tuldok.json, not to the current directory or project folder.",
                      rendered)
        launch = [*self.preview[:2], '--for-save', '--pin-local-file', 'DATA']
        tail = [*self.preview[2:], '{env.DATA}']
        valid = self.guarded('cli', [*launch, fixture.name, *tail])
        self.assertEqual((valid.returncode, valid.stderr), (0, ''))
        self.assertEqual(json.loads(valid.stdout)['definition']['run']['local_inputs'],
                         {'DATA': 'file:' + hashlib.sha256(fixture.read_bytes()).hexdigest()})
        self.assertNotIn(fixture.name, valid.stdout)
        for relative in ('research-code/' + fixture.name, '../research-code/' + fixture.name):
            with self.subTest(relative=relative):
                refused = self.guarded('cli', [*launch, relative, *tail])
                self.assertEqual((refused.returncode, refused.stdout), (1, ''))
                self.assertEqual(refused.stderr,
                                 'Select a readable regular file under the project code root '
                                 '(up to 16 MiB, without links).\n')
                self.assertNotIn(fixture.name, refused.stderr)
        self.assertEqual(self.inventory(), before)

    def test_preview_warns_when_explicit_code_selection_excludes_a_declared_source(self):
        code = self.root / 'actual'
        code.mkdir()
        tools = code / 'tools'
        tools.mkdir()
        (tools / 'fit.py').write_text('raise AssertionError("Do not execute")\\n')
        (tools / 'config.json').write_text('{}')
        (tools / 'fit.py.backup').write_text('Not an entry or declared source')
        (code / 'private.csv').write_text('Synthetic private source')
        project = self.root / 'project'
        v1.initialize(project, 'Selected sources', code_root='../actual')
        manifest_path = project / folder.PROJECT_FILE
        manifest = json.loads(manifest_path.read_bytes())
        argv = ['script', '--preview', '--for-save', '--stdlib', '--output', 'cases=cases.csv',
                '--source', 'tools/config.json', '--pin-local-file', 'DATA', 'private.csv', 'project',
                'baseline', '--', 'python', 'tools/fit.py', '{env.DATA}', '{output}/cases.csv']
        expected = ('Declared sources outside code_paths: "tools/config.json". '
                    'Review the selection in tuldok.json before building.')
        for selection, warning in (
                (None, None), (['tools'], None),
                (['tools/fit.py', 'tools/config.json'], None),
                (['tools/fit.py', 'tools/fit.py.backup'], expected),
                (['tools/fit.py.backup'], expected.replace('"tools/config.json"', '"tools/fit.py", "tools/config.json"'))):
            with self.subTest(selection=selection):
                selected = dict(manifest, code_paths=selection) if selection is not None else manifest
                manifest_path.write_text(json.dumps(selected))
                before = self.inventory()
                result = self.guarded('cli', argv)
                self.assertEqual((result.returncode, result.stderr), (0, ''))
                preview = json.loads(result.stdout)
                self.assertEqual(preview['state'], 'declaration-only')
                self.assertEqual(preview['definition']['run']['sources'], ['tools/fit.py', 'tools/config.json'])
                self.assertNotIn('private.csv', result.stdout)
                self.assertEqual(self.inventory(), before)
                advisories = [note for note in preview['notes'] if 'outside code_paths:' in note]
                self.assertEqual(advisories, [warning] if warning else [])
                if warning:
                    stripped = {**preview, 'notes': [note for note in preview['notes'] if note != warning]}
                    self.assertEqual(scripts.reopen_preview(project, preview, {'DATA': 'private.csv'}),
                                     scripts.reopen_preview(project, stripped, {'DATA': 'private.csv'}))

    def test_source_selection_advice_bounds_names(self):
        sources = ['check.py', 'data/leading.json', 'data/other.json', 'data/omit-one.json', 'data/omit-two.json']
        warning = scripts._source_selection_advice({'code_paths': ['check.py']}, sources)
        self.assertIn('"data/leading.json", "data/other.json", "data/omit-one.json" and 1 more', warning)
        self.assertNotIn('data/omit-two.json', warning)
        self.assertIsNone(scripts._source_selection_advice({'code_paths': ['../bad']}, sources))
        self.assertIsNone(scripts._source_selection_advice({'code_paths': ['data/leading.json']}, ['data']))

    def test_existing_manifest_locates_code_and_retains_suggestions(self):
        code = self.root / 'actual'
        (code / 'task').mkdir(parents=True)
        (code / 'task' / '__init__.py').write_text('raise AssertionError("Do not import")\n')
        (code / 'task' / '__main__.py').write_text('raise AssertionError("Do not execute")\n')
        (code / 'settings.json').write_text('{}')
        v1.initialize(self.root / 'project', 'Real project', code_root='../actual')
        (self.root / 'review.json').write_text('{"sources":["settings.json"]}')
        before = self.inventory()
        args = ['script', '--preview', '--python', '3.11', '--package', 'numpy=2.3.5',
                '--output', 'cases=cases.csv', '--sources-from', 'review.json', 'project', 'variant', '--',
                'python', '-m', 'task', '{output}']
        result = self.guarded('cli', args)
        self.assertEqual(result.returncode, 0, result.stderr)
        draft = json.loads(result.stdout)
        self.assertEqual(draft['definition']['run']['sources'], ['task/__init__.py', 'task/__main__.py',
                                                               'settings.json'])
        self.assertEqual(draft['environment_request'], {'python': '3.11', 'packages': {'numpy': '2.3.5'}})
        self.assertEqual(self.inventory(), before)
        no_pin = self.guarded('api', dict(self.selection, packages=None, command=['python', '-m', 'task', '{output}']))
        self.assertEqual(no_pin.returncode, 0, no_pin.stderr)
        self.assertIsNone(json.loads(no_pin.stdout)['environment_request']['packages'])

    def test_preview_refuses_bad_declarations_and_unavailable_sources(self):
        for changes, expected in [
                ({'outputs': {'cases': '../cases.csv'}}, '/run/outputs/cases/path'),
                ({'command': ['python', 'fit.py', '{inputs.unknown}']}, '/run/command/2'),
                ({'study': {'subjects': [{'name': 'a'}]}, 'outputs': {'results': 'values.json'}}, '/metrics'),
                ({'sources': ['missing.py']}, '/run/sources/1'),
                ({'packages': {'numpy': '>=2.3'}}, '/packages/numpy'),
                ({'command': ['python', '-c', 'print(1)']}, None),
                ({'command': ['python', 'fit.py', 'bad\0argument']}, None)]:
            with self.subTest(changes=changes):
                result = self.guarded('api', dict(self.selection, **changes))
                self.assertEqual(result.returncode, 1, result.stderr)
                error = json.loads(result.stdout)
                self.assertEqual(error['code'], 'invalid')
                if expected:
                    self.assertIn(expected, [p['pointer'] for p in error['problems']])
        invalid = self.preview.copy()
        invalid[invalid.index('cases=cases.csv')] = 'cases=../cases.csv'
        result = self.guarded('cli', invalid)
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('/run/outputs/cases/path', result.stderr)

    def test_preview_rejects_incompatible_database_and_unsafe_inputs(self):
        result = self.guarded('cli', [*self.preview[:2], '--database-url', 'secret', *self.preview[2:]])
        self.assertEqual((result.returncode, result.stdout), (2, ''))
        self.assertNotIn('secret', result.stderr)
        (self.root / 'review.json').symlink_to('fit.py')
        result = self.guarded('cli', [*self.preview[:2], '--sources-from', 'review.json', *self.preview[2:]])
        self.assertEqual((result.returncode, result.stdout), (2, ''))
        self.assertIn('symbolic link', result.stderr)
        (self.root / 'link.py').symlink_to('fit.py')
        result = self.guarded('api', dict(self.selection, command=['python', 'link.py', '{output}']))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)['code'], 'invalid')

    def test_file_pin_cli_api_and_manual_preview_match_without_storing_path(self):
        code = self.root / 'ordinary'
        code.mkdir()
        (code / 'fit.py').write_text('raise AssertionError("Do not execute")\n')
        fixture = code / 'selected fixture.json'
        fixture.write_bytes(b'{"a":17}\n')
        v1.initialize(self.root / 'project', 'Real project', code_root='../ordinary')
        before = self.inventory()
        command = [*self.command, '--fixture', '{env.DATA}', '--labels', '{env.LABELS}']
        pin = 'file:' + hashlib.sha256(fixture.read_bytes()).hexdigest()
        labels = 'tree:' + '0' * 64
        args = [*self.preview[:2], '--pin-local-file', 'DATA', fixture.name, '--local-input', f'LABELS={labels}',
                *self.preview[2:9], '--', *command]
        cli = self.guarded('cli', args)
        api = self.guarded('api', dict(self.selection, command=command, local_inputs={'LABELS': labels},
                                       local_files={'DATA': fixture.name}))
        self.assertEqual((cli.returncode, cli.stderr, api.returncode, api.stderr), (0, '', 0, ''))
        self.assertEqual(json.loads(cli.stdout), json.loads(api.stdout))
        self.assertNotIn(fixture.name, cli.stdout)
        draft = json.loads(cli.stdout)
        self.assertEqual(draft['definition']['run']['local_inputs'], {'LABELS': labels, 'DATA': pin})
        self.assertEqual(draft['definition']['run']['command'], command)
        self.assertEqual(draft['definition']['run']['sources'], ['fit.py'])
        self.assertNotIn('DATA', draft['definition']['run']['env'])
        self.assertIn('working code root', draft['notes'].pop(1))
        manual = self.guarded('api', dict(self.selection, command=command,
                                          local_inputs={'LABELS': labels, 'DATA': pin}))
        self.assertEqual((manual.returncode, manual.stderr), (0, ''))
        self.assertEqual(draft, json.loads(manual.stdout))
        self.assertEqual(self.inventory(), before)
        fixture.write_bytes(b'{"a":18}\n')
        changed = self.guarded('cli', args)
        self.assertEqual((changed.returncode, changed.stderr), (0, ''))
        changed_definition = json.loads(changed.stdout)['definition']
        self.assertNotEqual(changed_definition['run']['local_inputs']['DATA'], pin)
        changed_definition['run']['local_inputs']['DATA'] = pin
        self.assertEqual(changed_definition, draft['definition'])

    def test_all_selected_files_match_manual_declaration_bytes_in_authored_order(self):
        (self.root / 'helper.py').write_text('raise AssertionError("Do not import")\n')
        (self.root / 'first.csv').write_text('one\n')
        (self.root / 'second.csv').write_text('two\n')
        paths = {'ZETA': 'first.csv', 'ALPHA': 'second.csv'}
        pins = {name: 'file:' + hashlib.sha256((self.root / path).read_bytes()).hexdigest()
                for name, path in paths.items()}
        command = [*self.command, '{env.ZETA}', '{env.ALPHA}', '{inputs.prior}']

        def preview(*options):
            return self.guarded('cli', [*self.preview[:2], '--source', 'helper.py',
                                        '--input', 'prior=steps/control:cases', *options,
                                        *self.preview[2:9], '--', *command])

        manual = preview('--local-input', f'ZETA={pins["ZETA"]}', '--local-input', f'ALPHA={pins["ALPHA"]}')
        self.assertEqual((manual.returncode, manual.stderr), (0, ''))
        self.assertEqual(list(json.loads(manual.stdout)['definition']['run']['local_inputs']), ['ZETA', 'ALPHA'])
        for options in [('--pin-local-file', 'ZETA', 'first.csv', '--pin-local-file', 'ALPHA', 'second.csv'),
                        ('--local-input', f'ZETA={pins["ZETA"]}', '--pin-local-file', 'ALPHA', 'second.csv')]:
            with self.subTest(options=options):
                selected = preview(*options)
                self.assertEqual((selected.returncode, selected.stderr), (0, ''))
                draft = json.loads(selected.stdout)
                self.assertIn('working code root', draft['notes'].pop(1))
                self.assertEqual(json.dumps(draft, ensure_ascii=False, indent=2) + '\n', manual.stdout)

    def test_file_pin_refuses_unsafe_or_ambiguous_explicit_paths(self):
        (self.root / 'project-secret.csv').write_text('contents')
        (self.root / 'link-secret.csv').symlink_to('project-secret.csv')
        command = [*self.command, '--data', '{env.DATA}']
        for files in ({'DATA': '../project-secret.csv'}, {'DATA': str(self.root / 'project-secret.csv')},
                      {'DATA': 'link-secret.csv'}, {'DATA': 'missing-secret.csv'}, {'DATA': '.'}):
            with self.subTest(files=files):
                result = self.guarded('api', dict(self.selection, command=command, local_files=files))
                self.assertEqual((result.returncode, result.stderr), (1, ''))
                self.assertNotIn('secret.csv', result.stdout)
        args = [*self.preview[:2], '--pin-local-file', 'DATA', 'absent-secret.csv', *self.preview[2:9],
                '--', *command]
        for bad, status in [(args[:2] + args[2:5] + args[2:], 2),
                            (args[:1] + args[2:], 2),
                            (args[:2] + ['--local-input', 'DATA=file:' + '0' * 64] + args[2:], 1),
                            (args, 1)]:
            result = self.guarded('cli', bad)
            self.assertEqual((result.returncode, result.stdout), (status, ''))
            self.assertNotIn('secret.csv', result.stderr)
        self.assertFalse((self.root / 'project').exists())

    def test_refuses_bad_placeholders_and_definitions_before_reading_fixture(self):
        local_files = {'DATA': 'data-secret.json'}
        for command, options in [
                (self.command, {}),
                ([*self.command, '--data={env.DATA}'], {}),
                (['python', '{env.DATA}', 'fit.py'], {}),
                ([*self.command, '{env.DATA}', '{env.NEEDS_PIN}'], {}),
                ([*self.command, '{env.DATA}'], {'outputs': {'cases': '../case.csv'}}),
                ([*self.command, '{env.DATA}'], {'packages': {'numpy': 'not a version'}}),
                ([*self.command, '{env.DATA}'], {'study': {'subjects': [{'name': 'test'}]},
                                                'outputs': {'results': 'value.json'}}),
                ]:
            with self.subTest(command=command, options=options), \
                    patch('tuldok_project.local_inputs.pin_project_file',
                          side_effect=AssertionError('invalid request must not read data')):
                with self.assertRaises(v1.Error):
                    v1.preview_script(**dict(self.selection, command=command, local_files=local_files, **options))

    def test_preview_benchmark_does_not_resolve_project_references(self):
        args = dict(self.selection, name='audit', outputs={'results': 'values.json'},
                    command=['python', 'fit.py', '{benchmark.name}', '{subject.name}',
                             '{inputs.cases}', '{output}/values.json'],
                    inputs={'cases': ['steps/missing', 'cases']},
                    study={'subjects': [{'name': 'control'}],
                           'metrics': [{'id': 'error', 'title': 'Error', 'better': 'lower'}]})
        result = self.guarded('api', args)
        self.assertEqual(result.returncode, 0, result.stderr)
        draft = json.loads(result.stdout)
        self.assertEqual(draft['target'], 'benchmarks/audit')
        self.assertEqual(draft['definition']['run']['inputs']['cases'],
                         {'from': 'steps/missing', 'output': 'cases'})
        self.assertIn('project references', draft['notes'][-1])
        self.assertFalse((self.root / 'project').exists())

    def test_script_rejects_assignment_in_environment_name_without_echoing_values(self):
        v1.initialize(self.root / 'project', 'Existing profile')
        before = self.inventory()
        message = ('--environment selects a declared environment by name, not NAME=VALUE. '
                   'For non-secret runtime variables, use run.env in a full step definition.')
        assignment = 'MODE=private value with spaces'
        for flag in ('--env', '--environment', '--env=' + assignment):
            with self.subTest(flag=flag):
                option = [flag] if flag.startswith('--env=') else [flag, assignment]
                result = self.guarded('cli', [*self.preview[:2], *option, *self.preview[2:]])
                self.assertEqual((result.returncode, result.stdout, result.stderr), (1, '', message + '\n'))
        with self.assertRaises(v1.Error) as sdk:
            v1.preview_script(**dict(self.selection, environment=assignment))
        self.assertEqual((sdk.exception.code, str(sdk.exception), sdk.exception.problems,
                          sdk.exception.references, sdk.exception.files), ('invalid', message, [], [], []))
        self.assertNotIn(assignment, str(sdk.exception))
        self.assertNotIn('private value', str(sdk.exception))
        for invalid in ('not a name', 'bad.name/=', '=blank'):
            with self.subTest(environment=invalid):
                result = self.guarded('cli', [*self.preview[:2], '--environment', invalid, *self.preview[2:]])
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (1, '', 'Use a short lowercase script and environment name.\n'))
        command = [*self.command, '--env', 'MODE=application-argument']
        for flag in ('--env', '--environment'):
            result = self.guarded('cli', [*self.preview[:2], flag, 'cpu', *self.preview[2:10], *command])
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            draft = json.loads(result.stdout)
            self.assertEqual(draft['definition']['run']['command'], command)
            self.assertEqual(draft['environment'], 'environments/cpu')
            self.assertNotIn('MODE', draft['definition']['run']['env'])
        self.assertEqual(self.inventory(), before)

    def test_configured_command_still_uses_existing_save_api(self):
        args = _parser().parse_args([option for option in self.preview if option != '--preview'])
        with patch.object(v1, 'script', return_value={'saved': True}) as saved, \
                patch.object(v1, 'preview_script', side_effect=AssertionError('preview called')), \
                redirect_stdout(StringIO()) as stdout:
            self.assertEqual(_script(args, 'existing-dsn'), 0)
        self.assertEqual(json.loads(stdout.getvalue()), {'saved': True})
        self.assertEqual(saved.call_args.args, ('project', 'baseline', self.command))
        self.assertEqual(saved.call_args.kwargs['dsn'], 'existing-dsn')
        self.assertEqual(saved.call_args.kwargs['packages'], {})

    def test_saveable_identity_is_opt_in_bounded_to_one_initialized_project(self):
        args = [*self.preview[:2], '--for-save', *self.preview[2:]]
        self.assertEqual(self.guarded('cli', args).returncode, 1)
        self.assertFalse((self.root / 'project').exists())
        v1.initialize(self.root / 'project', 'Research')
        before = self.inventory()
        cli = self.guarded('cli', args)
        api = self.guarded('api', dict(self.selection, for_save=True))
        self.assertEqual((cli.returncode, cli.stderr, api.returncode, api.stderr), (0, '', 0, ''))
        receipt = json.loads(cli.stdout)
        self.assertEqual(receipt, json.loads(api.stdout))
        ordinary = json.loads(self.guarded('cli', self.preview).stdout)
        self.assertNotIn('save_identity', ordinary)
        self.assertEqual(ordinary['definition'], receipt['definition'])
        self.assertEqual(receipt['save_identity']['project'], folder.read_project_file(self.root / 'project')['id'])
        missing_packages = self.guarded('cli', [word for word in args if word != '--stdlib'])
        self.assertEqual(missing_packages.returncode, 1, missing_packages.stderr)
        self.assertIn('--stdlib', missing_packages.stderr)
        self.assertEqual(self.inventory(), before)

    def test_save_route_uses_exact_existing_stage_and_never_runs(self):
        root = self.root / 'project'
        v1.initialize(root, 'Research')
        fixture = self.root / 'machine-private.csv'
        fixture.write_text('secret sample\n')
        chosen = dict(self.selection, directory=root, for_save=True, command=[*self.command, '{env.DATA}'],
                      local_files={'DATA': fixture.name}, python='3.11')
        receipt = v1.preview_script(**chosen)
        self.assertNotIn(fixture.name, json.dumps(receipt))
        candidate = self.root / 'draft.json'
        candidate.write_text(json.dumps(receipt))
        args = _parser().parse_args(['script', str(root), '--from-preview', str(candidate),
                                     '--pin-local-file', 'DATA', fixture.name])
        args.saved_preview = _read_script_preview(candidate)
        manifest = folder.read_project_file(root)
        profile = SimpleNamespace(project_id=manifest['id'], _state=lambda: {
            'project': manifest, 'folder': str(root), 'code_root': '..'})
        created = {}

        def definitions(additions):
            if created.keys() & additions.keys():
                raise v1.Error('Already exists.', 'exists')
            created.update(additions)

        def read_environment(_):
            if receipt['environment'] in created:
                return {'document': json.loads(created[receipt['environment']])}
            raise v1.Error('No environment.', 'not-found')

        profile.definition_record = read_environment
        profile.create_definitions = definitions
        profile.save = lambda: {'written': list(created)}
        store = SimpleNamespace(open_project=Mock(return_value=nullcontext(profile)))
        with patch('tuldok_project.store', store, create=True), redirect_stdout(StringIO()) as stdout:
            self.assertEqual(_script(args, 'explicit-profile'), 0)
            self.assertEqual(json.loads(stdout.getvalue())['definition'], receipt['definition'])
            self.assertEqual(json.loads(created['steps/baseline']), receipt['definition'])
            self.assertEqual(json.loads(created['environments/cpu'])['python'], '3.11')
            self.assertEqual(json.loads(created['environments/cpu'])['packages'], {})
            before = dict(created)
            with self.assertRaises(v1.Error) as repeated:
                v1.save_script_preview(root, receipt, local_files={'DATA': fixture.name}, dsn='explicit-profile')
            self.assertEqual(repeated.exception.code, 'exists')
            self.assertEqual(created, before)
        self.assertEqual(store.open_project.call_count, 2)
        self.assertFalse((root / 'steps').exists())  # The configured store seam, never an alternate file writer.

    def test_reviewed_existing_environment_python_conflict_points_to_explicit_fresh_preview(self):
        root = self.root / 'project'
        v1.initialize(root, 'Keep the selected runtime')
        manifest = folder.read_project_file(root)
        request = dict(self.selection, directory=str(root), environment='study', packages={'numpy': '2.3.5'},
                       for_save=True)
        receipt = v1.preview_script(**request)
        ref = 'environments/study'
        chosen_python = '3.11' if receipt['environment_request']['python'] != '3.11' else '3.12'
        runtime = {'kind': 'environment', 'title': 'Existing runtime', 'format': 'tuldok_definition_v1',
                   'device': 'cpu', 'python': chosen_python, 'packages': request['packages'].copy()}
        record = Mock(return_value={'document': runtime})
        definitions = Mock()
        saved = Mock(return_value={})
        profile = SimpleNamespace(project_id=manifest['id'], _state=lambda: {
            'project': manifest, 'folder': str(root), 'code_root': '..',
        }, definition_record=record, create_definitions=definitions, save=saved)
        provider = ModuleType('tuldok_project.store')
        provider.ProjectError = v1.Error
        provider.open_project = Mock(return_value=nullcontext(profile))
        driver = ModuleType('psycopg')
        driver.Error = type('UnusedDatabaseError', (Exception,), {})
        driver.connect = Mock(side_effect=AssertionError('no connection'))
        metadata = ModuleType('metadata')
        metadata.StorageError = type('UnusedProfileError', (Exception,), {})
        path = self.root / 'reviewed.json'
        path.write_text(json.dumps(receipt))
        cli = ['script', str(root), '--from-preview', str(path), '--database-url', 'inert']
        remedy = ('The environment definition’s Python version differs from this preview. Review its definition, '
                  'then make a fresh saveable preview with explicit --python MAJOR.MINOR.')
        generic = ref + ' differs. Select another environment or review its definition.'
        with (patch('tuldok_project.store', provider, create=True),
              patch.dict(sys.modules, {'tuldok_project.store': provider, 'psycopg': driver, 'metadata': metadata})):
            cases = [(runtime, remedy),
                     ({**runtime, 'packages': {'numpy': '2.3.6'}}, generic),
                     ({**runtime, 'device': 'cuda'}, generic)]
            for stored, expected in cases:
                with self.subTest(device=stored['device'], packages=stored['packages']):
                    record.return_value = {'document': stored}
                    record.reset_mock()
                    with self.assertRaises(v1.Error) as caught:
                        v1.save_script_preview(root, receipt, dsn='inert')
                    self.assertEqual((caught.exception.code, str(caught.exception)), ('conflict', expected))
                    self.assertEqual((caught.exception.files, caught.exception.references, caught.exception.problems),
                                     ([], [], []))
                    record.assert_called_once_with(ref)
                    record.reset_mock()
                    with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                        status = main(cli)
                    self.assertEqual((status, out.getvalue(), err.getvalue()), (1, '', expected + '\n'))
                    record.assert_called_once_with(ref)
                    definitions.assert_not_called()
                    saved.assert_not_called()
            record.return_value = {'document': runtime}
            # Keep ordinary explicit version conflicts unchanged, and omitted versions still reuse.
            direct = {key: value for key, value in request.items() if key != 'for_save'}
            with self.assertRaises(v1.Error) as ordinary:
                v1.script(**direct, python=receipt['environment_request']['python'], dsn='inert')
            self.assertEqual((ordinary.exception.code, str(ordinary.exception)), ('conflict', generic))
            definitions.assert_not_called()
            saved.assert_not_called()
            v1.script(**{**direct, 'name': 'configured-reuse'}, dsn='inert')
            self.assertEqual(set(definitions.call_args.args[0]), {'steps/configured-reuse'})
            definitions.reset_mock()
            saved.reset_mock()
            # A real public preview with the explicitly chosen version preserves argv and all pins.
            flags = ['script', '--preview', '--for-save', '--environment', 'study', '--package', 'numpy=2.3.5',
                     '--python', chosen_python, '--seconds', '90', '--output', 'cases=cases.csv',
                     'project', 'baseline', '--', *self.command]
            preview = self.guarded('cli', flags)
            self.assertEqual((preview.returncode, preview.stderr), (0, ''))
            revised = json.loads(preview.stdout)
            self.assertEqual(revised, v1.preview_script(**request, python=chosen_python))
            self.assertEqual(revised['definition'], receipt['definition'])
            path.write_text(preview.stdout)
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                status = main(cli)
            self.assertEqual((status, err.getvalue()), (0, ''))
            self.assertEqual(json.loads(out.getvalue())['definition'], receipt['definition'])
            self.assertEqual({ref:json.loads(value) for ref,value in definitions.call_args.args[0].items()},
                             {'steps/baseline': receipt['definition']})
            definitions.assert_called_once()
            saved.assert_called_once_with()
            driver.connect.assert_not_called()
        self.assertFalse((root / 'steps').exists())

    def test_vary_without_saved_wall_limit_explains_create_only_recovery(self):
        root = self.root / 'project'
        v1.initialize(root, 'Research')
        manifest = folder.read_project_file(root)
        profiles = {'project': manifest, 'folder': str(root), 'code_root': '..'}
        records = {}

        def record(target):
            if target not in records:
                raise v1.Error('Does not exist.', 'not-found')
            text = records[target]
            return {'text': text, 'document': json.loads(text), 'unsaved': False, 'removed': False}

        def create(additions):
            if records.keys() & additions.keys():
                raise v1.Error('Already exists.', 'exists')
            records.update(additions)

        project = SimpleNamespace(project_id=manifest['id'], _state=lambda: profiles,
                                  definition_record=record, create_definitions=create,
                                  save=lambda: {}, preview_creation=Mock())
        provider = ModuleType('tuldok_project.store')
        provider.ProjectError = v1.Error
        provider.open_project = lambda *_a, **_k: nullcontext(project)
        opts = dict(self.selection, directory=root, for_save=True)
        baseline = v1.preview_script(**dict(opts, seconds=None))
        generic = 'Choose a Python step with an environment, named outputs and a wall limit.'
        message = ('This baseline has no wall limit. Keep it unchanged. Save a new baseline with '
                   'the same command and inputs and an explicit wall limit, then vary the new name. '
                   'If you created the original with tu script, use --seconds N when saving the new one.')
        client = ModuleType('psycopg')
        client.Error = type('NoDatabase', (Exception,), {})
        metadata = ModuleType('metadata')
        metadata.StorageError = type('NoProfile', (Exception,), {})

        def refusal(expected):
            before = dict(records)
            with self.assertRaises(v1.Error) as raised:
                v1.preview_variant(root, 'baseline', 'scaled', append=['--scale'])
            self.assertEqual((raised.exception.code, str(raised.exception), raised.exception.problems),
                             ('invalid', expected, []))
            self.assertEqual(records, before)
            project.preview_creation.assert_not_called()

        with patch('tuldok_project.store', provider, create=True), \
                patch.dict(sys.modules, {'tuldok_project.store': provider, 'psycopg': client, 'metadata': metadata}):
            v1.save_script_preview(root, baseline)
            refusal(message)
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                code = main(['vary', str(root), 'baseline', 'scaled', '--preview', '--append=--scale',
                             '--database-url', 'test-profile'])
            self.assertEqual((code, out.getvalue(), err.getvalue()), (1, '', message + '\n'))
            original = records['steps/baseline']
            settings_step = json.loads(original)
            settings_step['run']['settings'] = {'fold': 3}
            settings_step['run']['command'].extend(['--settings', '{settings}'])
            text = json.dumps(settings_step)
            definition = folder.Definition('steps/baseline.json', text.encode(), '', None,
                                           settings_step, 'step', 'baseline')
            problems = []
            check.check_definition(definition, (), lambda *values: problems.append(values))
            self.assertFalse(problems)
            records['steps/baseline'] = text
            refusal(message)
            with self.assertRaises(v1.Error) as script_refusal:
                v1.preview_script(**dict(opts, name='not-a-settings-copy', command=settings_step['run']['command']))
            self.assertIn('/run/command/' + str(len(settings_step['run']['command']) - 1),
                          [problem.pointer for problem in script_refusal.exception.problems])
            self.assertEqual(records['steps/baseline'], text)
            cpu = records['environments/cpu']
            for mutate in (
                    lambda run: run.pop('outputs'),
                    lambda run: run.pop('environment'),
                    lambda run: run.update(environment='environments/missing'),
                    lambda run: run.update(command=['python', '-m']),
                    lambda run: run.update(command=['python', '/outside/fit.py']),
                    lambda run: run['resources'].update(wall_hours=0),
                    lambda run: run['resources'].update(gpu=True)):
                with self.subTest(change=mutate):
                    step = json.loads(original)
                    mutate(step['run'])
                    records['steps/baseline'] = json.dumps(step)
                    refusal(generic)
            records['steps/baseline'] = original
            records['environments/cpu'] = json.dumps(dict(json.loads(cpu), device='gpu'))
            refusal(generic)
            records['environments/cpu'] = cpu

            with self.assertRaises(v1.Error) as duplicate:
                v1.save_script_preview(root, v1.preview_script(**opts))
            self.assertEqual(duplicate.exception.code, 'exists')
            control = v1.preview_script(**dict(opts, name='bounded-control'))
            v1.save_script_preview(root, control)
            proposal = v1.preview_variant(root, 'bounded-control', 'scaled', append=['--scale'])
            project.preview_creation.assert_called_once_with('steps/scaled', proposal['text'])
            self.assertNotIn('steps/scaled', records)
            v1.save_variant(root, proposal=proposal)
            self.assertEqual(records['steps/baseline'], original)
            self.assertEqual(json.loads(records['steps/bounded-control']), control['definition'])
            self.assertEqual(json.loads(records['steps/scaled'])['run']['command'], [*self.command, '--scale'])

    def test_retargeting_tampering_and_stale_private_files_refuse_before_store(self):
        root = self.root / 'project'
        other = self.root / 'other'
        v1.initialize(root, 'Research')
        v1.initialize(other, 'Another project')
        fixture = self.root / 'private.csv'
        fixture.write_text('one\n')
        chosen = dict(self.selection, directory=root, for_save=True, command=[*self.command, '{env.DATA}'],
                      local_files={'DATA': fixture.name})
        receipt = v1.preview_script(**chosen)
        legacy = v1.preview_script(**dict(chosen, for_save=False))
        changed_target = deepcopy(receipt)
        changed_target['target'] = 'steps/replaced'
        forged = deepcopy(receipt)
        forged['definition']['run']['env']['PYTHONPATH'] = '../unexpected'
        forged['save_identity'] = scripts._save_identity(folder.read_project_file(root), forged)
        fixture.write_text('changed\n')
        for directory, draft, local_files, code in [
                (other, receipt, {'DATA': fixture.name}, 'stale'),
                (root, changed_target, {'DATA': fixture.name}, 'stale'),
                (root, forged, {'DATA': fixture.name}, 'invalid'),
                (root, legacy, {'DATA': fixture.name}, 'invalid'),
                (root, receipt, {}, 'invalid'),
                (root, receipt, {'DATA': fixture.name}, 'stale')]:
            with self.subTest(code=code, directory=directory), self.assertRaises(v1.Error) as failure:
                v1.save_script_preview(directory, draft, local_files=local_files)
            self.assertEqual(failure.exception.code, code)
            self.assertNotIn(fixture.name, str(failure.exception))
        self.assertFalse((root / 'steps').exists())

    def test_interrupted_pin_reselection_names_only_reviewed_missing_or_mismatched_inputs(self):
        root = self.root / 'project'
        v1.initialize(root, 'Interrupted trial')
        original = {'TRAIN': 'private original TRAIN.csv', 'LABELS': 'private original LABELS.csv'}
        renamed = {'TRAIN': 'private recipient TRAIN.csv', 'LABELS': 'private recipient LABELS.csv'}
        for paths in (original, renamed):
            for name, path in paths.items():
                (self.root / path).write_text('different synthetic fixture for ' + name)
        chosen = dict(self.selection, directory=root, for_save=True,
                      command=[*self.command, '{env.TRAIN}', '{env.LABELS}'])
        receipt = v1.preview_script(**chosen, local_files=original)
        self.assertEqual(v1.preview_script(**chosen, local_files=renamed), receipt)
        fake_store = SimpleNamespace(open_project=Mock(side_effect=AssertionError('managed store boundary')))
        pin_values = receipt['definition']['run']['local_inputs'].values()
        secret_name = 'private/extra name or path'
        extra = {secret_name: 'private extra selection'}
        with patch('tuldok_project.store', fake_store, create=True):
            for selection, code, expected in [
                    ({'TRAIN': renamed['TRAIN'], **extra}, 'invalid', 'Reselect a file matching the reviewed pin for: LABELS.'),
                    ({'LABELS': renamed['LABELS']}, 'invalid', 'Reselect a file matching the reviewed pin for: TRAIN.'),
                    ({**renamed, **extra}, 'invalid', 'Supply file selections only for names in the reviewed preview.'),
                    ({**renamed, 'LABELS': renamed['TRAIN']}, 'stale', 'Local input LABELS does not match the reviewed '
                    'pin. Select matching contents to retry; make a new preview only if you intend to change this input.')]:
                with self.subTest(code=code, selected=list(selection)), self.assertRaises(v1.Error) as denied:
                    v1.save_script_preview(root, receipt, local_files=selection)
                self.assertEqual(denied.exception.code, code)
                self.assertEqual(str(denied.exception), expected)
                for secret in (*original.values(), *renamed.values(), *pin_values, secret_name, *extra.values()):
                    self.assertNotIn(secret, str(denied.exception))
            fake_store.open_project.assert_not_called()
            with self.assertRaisesRegex(AssertionError, 'managed store boundary'):
                v1.save_script_preview(root, receipt, local_files=renamed)
            fake_store.open_project.assert_called_once_with(root.resolve(), dsn=None)
        self.assertFalse((root / 'steps').exists())

    def test_stdin_save_uses_reviewed_argv_and_reselects_only_matching_private_input(self):
        from io import BytesIO

        code = self.root / 'existing'
        code.mkdir()
        (code / 'fit.py').write_text(
            'import argparse\n'
            'p = argparse.ArgumentParser()\n'
            'p.add_argument("output"); p.add_argument("--input", required=True)\n'
            'args = p.parse_args()\n'
            'raise AssertionError("Never execute the adoption fixture")\n')
        original = code / 'private original.csv'
        renamed = code / 'same contents under another name.csv'
        different = code / 'different contents.csv'
        original.write_text('truth,prediction\n1,0\n')
        renamed.write_bytes(original.read_bytes())
        different.write_text('truth,prediction\n1,1\n')
        root = self.root / 'project'
        v1.initialize(root, 'Keep ordinary research', code_root='../existing')
        manifest = folder.read_project_file(root)

        # An ordinary argparse script can accept a local input via its normal option.
        # Never run the script or open the configured store during this preview.
        command = ['python', '-u', 'fit.py', '{output}', '--input', '{env.DATA}']
        preview = self.guarded('cli', [
            'script', '--preview', '--for-save', '--stdlib', '--seconds', '60',
            '--pin-local-file', 'DATA', original.name, '--output', 'cases=cases.csv',
            'project', 'baseline', '--', *command,
        ])
        self.assertEqual((preview.returncode, preview.stderr), (0, ''))
        receipt = json.loads(preview.stdout)
        self.assertEqual(receipt['definition']['run']['command'], command)
        for private in (original, renamed, different):
            self.assertNotIn(private.name, preview.stdout)
        before = self.inventory()

        records = {}
        profile = SimpleNamespace(project_id=manifest['id'], _state=lambda: {
            'project': manifest, 'folder': str(root), 'code_root': '../existing',
        })

        def create(additions):
            if records.keys() & additions.keys():
                raise v1.Error('A reviewed definition already exists.', 'exists')
            records.update(additions)

        def record(reference):
            if reference not in records:
                raise v1.Error('No environment.', 'not-found')
            return {'document': json.loads(records[reference])}

        profile.create_definitions = create
        profile.definition_record = record
        profile.save = Mock(return_value={})
        store = ModuleType('tuldok_project.store')
        store.ProjectError = v1.Error
        store.open_project = Mock(side_effect=lambda *_a, **_k: nullcontext(profile))
        psycopg = ModuleType('psycopg')
        psycopg.Error = type('UnusedDatabaseError', (Exception,), {})
        metadata = ModuleType('metadata')
        metadata.StorageError = type('UnusedProfileError', (Exception,), {})

        def go(selection):
            stdin = SimpleNamespace(buffer=BytesIO(preview.stdout.encode()))
            argv = ['script', str(root), '--from-preview', '-', '--pin-local-file', 'DATA',
                    selection.name, '--database-url', 'isolated-store']
            with patch.object(sys, 'stdin', stdin), redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                status = main(argv)
            return status, out.getvalue(), err.getvalue()

        with patch('tuldok_project.store', store, create=True), \
                patch.dict(sys.modules, {'tuldok_project.store': store, 'psycopg': psycopg, 'metadata': metadata}):
            denied, out, err = go(different)
            self.assertEqual((denied, out), (1, ''))
            self.assertIn('Local input DATA does not match the reviewed pin.', err)
            self.assertNotIn(different.name, err)
            store.open_project.assert_not_called()
            profile.save.assert_not_called()

            saved, out, err = go(renamed)
            self.assertEqual((saved, err), (0, ''))
            self.assertEqual(json.loads(out)['definition'], receipt['definition'])
            self.assertEqual(json.loads(records['steps/baseline']), receipt['definition'])
            self.assertNotIn(renamed.name, out)
            store.open_project.assert_called_once_with(root.resolve(), dsn='isolated-store')
            profile.save.assert_called_once_with()

        self.assertEqual(self.inventory(), before)
        self.assertFalse((root / 'steps').exists())  # Synthetic configured-store seam, no alternative writer.

    def test_save_cli_rejects_overrides_before_database_lookup(self):
        base = ['script', 'project', '--from-preview', 'draft-do-not-read.json']
        for options in (['--environment', 'cpu'], ['--output', 'cases=other.csv'], ['--sources-from', '-'],
                        ['--local-input', 'DATA=file:wrong'], ['--preview'], ['--for-save'], ['--stdlib'],
                        ['--title', 'changed'], ['--yes']):
            with self.subTest(options=options):
                denied = self.guarded('cli', [*base, *options])
                self.assertEqual(denied.returncode, 2, denied.stderr)
                self.assertNotIn('No database', denied.stderr)

    def test_save_cli_refuses_untrusted_receipt_file_before_database_lookup(self):
        (self.root / 'bad.json').write_text('{"secret-note":1,"secret-note":2}')
        (self.root / 'large.json').write_text(' ' * (folder.DEFINITION_LIMIT + 1))
        (self.root / 'linked.json').symlink_to('bad.json')
        os.mkfifo(self.root / 'pipe.json')
        for path in ('bad.json', 'large.json', 'linked.json', 'pipe.json'):
            with self.subTest(path=path):
                denied = self.guarded('cli', ['script', 'project', '--from-preview', path])
                self.assertEqual(denied.returncode, 2, denied.stderr)
                self.assertIn('bounded regular JSON', denied.stderr)
                self.assertNotIn('secret-note', denied.stderr)

    def test_renamed_reviewed_script_requires_a_new_exact_preview_before_store(self):
        root = self.root / 'project'
        manifest = v1.initialize(root, 'Rename ordinary code')
        original = self.root / 'fit.py'
        replacement = self.root / 'renamed fit.py'
        argv = ['script', '--preview', '--for-save', '--stdlib', '--seconds', '90', '--output',
                'cases=cases.csv', 'project', 'baseline', '--']
        old_cli = self.guarded('cli', [*argv, *self.command])
        self.assertEqual((old_cli.returncode, old_cli.stderr), (0, ''))
        reviewed = json.loads(old_cli.stdout)
        self.assertEqual(reviewed['definition']['run']['command'], self.command)
        original.rename(replacement)
        before = self.inventory()

        store = SimpleNamespace(open_project=Mock(side_effect=AssertionError('no store before replay checks')))
        with patch('tuldok_project.store', store, create=True):
            with self.assertRaises(v1.Error) as absent:
                v1.save_script_preview(root, reviewed)
            self.assertEqual(absent.exception.code, 'invalid')  # Unresolved regular source, not a classification guess.
            store.open_project.assert_not_called()

            # Rewriting the command in a previously reviewed envelope is not a new preview.
            retargeted = deepcopy(reviewed)
            command = [*self.command]
            command[2] = replacement.name
            retargeted['definition']['run']['command'] = command
            retargeted['definition']['run']['sources'] = [replacement.name]
            with self.assertRaises(v1.Error) as changed:
                v1.save_script_preview(root, retargeted)
            self.assertEqual(changed.exception.code, 'stale')
            store.open_project.assert_not_called()

        new_cli = self.guarded('cli', [*argv, *command])
        new_sdk = self.guarded('api', dict(self.selection, command=command, for_save=True))
        self.assertEqual((new_cli.returncode, new_cli.stderr, new_sdk.returncode, new_sdk.stderr),
                         (0, '', 0, ''))
        current = json.loads(new_cli.stdout)
        self.assertEqual(current, json.loads(new_sdk.stdout))
        self.assertEqual(current['target'], 'steps/baseline')
        self.assertEqual(current['save_identity']['project'], manifest['id'])
        self.assertNotEqual(current['save_identity'], reviewed['save_identity'])
        expected = deepcopy(reviewed['definition'])
        expected['run']['command'] = command
        expected['run']['sources'] = [replacement.name]
        self.assertEqual(current['definition'], expected)
        self.assertEqual(current['environment_request'], reviewed['environment_request'])
        self.assertEqual(self.inventory(), before)
        self.assertFalse((root / 'steps').exists())

    def test_save_refuses_current_entry_resolution_drift(self):
        root = self.root / 'project'
        v1.initialize(root, 'Research')
        (self.root / 'fit').mkdir()
        receipt = v1.preview_script(**dict(self.selection, directory=root, for_save=True,
                                          command=['python', '-m', 'fit', '{output}']))
        self.assertEqual(receipt['definition']['run']['sources'], ['fit.py'])
        for path in ('__init__.py', '__main__.py'):
            (self.root / 'fit' / path).write_text('raise AssertionError("Never execute")')
        with self.assertRaises(v1.Error) as denied:
            v1.save_script_preview(root, receipt)
        self.assertEqual(denied.exception.code, 'stale')
        self.assertFalse((root / 'steps').exists())
