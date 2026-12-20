from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tuldok_project import v1
from tuldok_project.__main__ import _parser, _script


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

    def guarded(self, mode, arguments):
        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1',
                   TULDOK_DATABASE_URL='must not be read', DATA='must not be read', NEEDS_PIN='must not be read')
        return subprocess.run([sys.executable, '-B', '-c', GUARD, mode, json.dumps(arguments)],
                              cwd=self.root, env=env, capture_output=True, text=True)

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
