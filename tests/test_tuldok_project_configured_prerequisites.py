"""Configured CLI prerequisites refuse cleanly before touching the database runtime."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUARD = r'''
import importlib.abc, json, os, socket, subprocess, sys
for key in list(os.environ):
    if key.startswith(('TULDOK_', 'PG')):
        os.environ.pop(key, None)
attempts = []
class UnavailableDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.partition('.')[0] == 'psycopg':
            attempts.append(fullname)
            if sys.argv[2] == 'import-error':
                raise ImportError('Unrelated import failure')
            raise ModuleNotFoundError('Driver unavailable for this test', name=sys.argv[2])
sys.meta_path.insert(0, UnavailableDriver())
try:
    import psycopg
except (ModuleNotFoundError, ImportError):
    pass
else:
    raise AssertionError('Import blocker positive control failed')
assert attempts == ['psycopg']
attempts.clear()
def forbidden(*args, **kwargs):
    raise AssertionError('A prerequisite refusal cannot connect or launch processes')
socket.socket.connect = forbidden
subprocess.Popen = forbidden
if sys.argv[3] != '-':
    os.environ['TULDOK_DATABASE_URL'] = sys.argv[3]
from tuldok_project.__main__ import main
try:
    status = main(json.loads(sys.argv[1]))
except (ModuleNotFoundError, ImportError) as error:
    print(json.dumps(dict(error=type(error).__name__, name=getattr(error, 'name', None))))
    status = 97
assert not {'tuldok_project.store', 'tuldok_project.builds', 'metadata'} & sys.modules.keys()
print(json.dumps(dict(driver_attempts=attempts)), file=sys.stderr)
sys.exit(status)
'''


class ConfiguredPrerequisites(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root / 'project'
        self.project.mkdir()
        (self.project / 'tuldok.json').write_text(json.dumps(dict(
            format='tuldok_project_v1', id='a' * 32, name='Inert prerequisite check')))
        self.receipt = self.root / 'receipt.json'
        self.receipt.write_text(json.dumps(dict(format='tuldok_replay_v1', project='a' * 32,
            validation=['steps/baseline'], final=[], validation_inputs='b' * 64, all_inputs='b' * 64,
            runs={'steps/baseline': dict(run='c' * 32, commit='d' * 40, files={'result': 'e' * 64})})))

    def inventory(self):
        return {str(path.relative_to(self.root)): path.read_bytes()
                for path in self.root.rglob('*') if path.is_file()}

    def run_cli(self, *args, error_name='psycopg', environment_dsn='-'):
        before = self.inventory()
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(('TULDOK_', 'PG'))}
        env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run([sys.executable, '-B', '-c', GUARD, json.dumps(list(map(str, args))),
                                 error_name, environment_dsn], cwd=self.root, env=env,
                                capture_output=True, text=True)
        lines = result.stderr.splitlines()
        record = json.loads(lines.pop())
        result.stderr = '\n'.join(lines) + ('\n' if lines else '')
        self.assertEqual(before, self.inventory())
        return result, record

    def test_missing_database_uses_existing_diagnostic_without_importing_driver(self):
        for arguments in (('plan', self.project), ('plan', self.project, '--json'),
                          ('build', self.project), ('open', self.project),
                          ('list', self.project, '--json'), ('saved-case', self.project, '--check', 'f' * 64)):
            with self.subTest(command=arguments[0]):
                result, guard = self.run_cli(*arguments)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, '')
                self.assertEqual(result.stderr, 'No database is set: pass --database-url or set '
                                               'TULDOK_DATABASE_URL.\n')
                self.assertEqual(guard['driver_attempts'], [])

    def test_resume_keeps_its_text_only_unchecked_fallback_and_json_refusal(self):
        result, guard = self.run_cli('resume', self.project, self.receipt)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, '')
        self.assertIn('Named receipt · recorded citations only', result.stderr)
        self.assertIn('No plan or comparison was run.', result.stderr)
        self.assertIn('No database is set:', result.stderr)
        self.assertEqual(guard['driver_attempts'], [])
        result, guard = self.run_cli('resume', self.project, self.receipt, '--json')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertNotIn('Named receipt', result.stderr)
        self.assertEqual(guard['driver_attempts'], [])

    def test_direct_missing_driver_is_actionable_and_never_echoes_supplied_configuration(self):
        opaque = 'opaque private configuration must not be printed'
        for arguments, environment in ((('plan', self.project, '--database-url', opaque), '-'),
                                       (('plan', self.project, '--json'), opaque),
                                       (('build', self.project, '--database-url', opaque), '-')):
            with self.subTest(command=arguments[0], environment=environment != '-'):
                result, guard = self.run_cli(*arguments, environment_dsn=environment)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, '')
                self.assertIn('PostgreSQL Python client is not installed', result.stderr)
                self.assertIn('docs/research-projects.md', result.stderr)
                self.assertNotIn(opaque, result.stdout + result.stderr)
                self.assertNotIn('Traceback', result.stderr)
                self.assertEqual(guard['driver_attempts'], ['psycopg'])

    def test_unrelated_and_nested_import_failures_are_not_relabelled_as_missing_driver(self):
        for name, error in (('psycopg.other', 'ModuleNotFoundError'),
                            ('other_dependency', 'ModuleNotFoundError'), ('import-error', 'ImportError')):
            with self.subTest(error=name):
                result, guard = self.run_cli('plan', self.project, '--database-url', 'not-opened', error_name=name)
                self.assertEqual(result.returncode, 97)
                record = json.loads(result.stdout)
                self.assertEqual(record['error'], error)
                self.assertEqual(record['name'], None if error == 'ImportError' else name)
                self.assertNotIn('client is not installed', result.stderr)
                self.assertEqual(guard['driver_attempts'], ['psycopg'])
