from contextlib import redirect_stdout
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
                   TULDOK_DATABASE_URL='must not be read')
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
