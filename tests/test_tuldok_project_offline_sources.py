"""Preview ordinary Python source dependencies without a database driver or execution."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
GUARD = r'''
import importlib.abc, json, runpy, socket, subprocess, sys
attempts = []
class NoDatabaseDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.partition('.')[0] == 'psycopg':
            attempts.append(fullname)
            raise ModuleNotFoundError('Driver deliberately unavailable', name=fullname)
sys.meta_path.insert(0, NoDatabaseDriver())
try:
    import psycopg
except ModuleNotFoundError as error:
    assert error.name == 'psycopg' and attempts == ['psycopg']
else:
    raise AssertionError('Driver guard did not refuse the positive control')
attempts.clear()
def refuse(*args, **kwargs):
    raise AssertionError('Source review must not launch a process or connect to a service')
subprocess.Popen = refuse
socket.socket.connect = refuse

mode, *command = sys.argv[1:]
status = 0
if mode == 'api':
    from tuldok_project import v1
    print(json.dumps(v1.sources('.', command)))
else:
    sys.argv = ['tuldok_project', 'sources', '.', '--', *command]
    try:
        runpy.run_module('tuldok_project', run_name='__main__')
    except SystemExit as exc:
        status = exc.code
assert not attempts and 'tuldok_project.store' not in sys.modules
sys.exit(status)
'''


class OfflineSources(unittest.TestCase):
    def test_source_preview_matches_cli_without_driver_or_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixtures = {
                'fit.py': 'from local import predict\nraise AssertionError("do not execute the entry")\n',
                'local.py': 'from pathlib import Path\nPath("unexpected-run").touch()\n'
                            'def predict(): return 1\n',
            }
            for name, source in fixtures.items():
                (root / name).write_text(source, encoding='utf-8')
            env = {key: value for key, value in os.environ.items() if not key.startswith('TULDOK_')}
            env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
            results = []
            for mode in ('api', 'cli'):
                preview = subprocess.run(
                    [sys.executable, '-B', '-c', GUARD, mode, 'python', 'fit.py', 'ordinary-argument'],
                    cwd=root, env=env, text=True, capture_output=True, timeout=20)
                self.assertEqual(preview.returncode, 0, preview.stderr)
                self.assertEqual(preview.stderr, '')
                self.assertNotIn(str(root), preview.stdout)
                results.append(json.loads(preview.stdout))
            self.assertEqual(results[0], results[1])
            self.assertEqual(results[0]['sources'], ['fit.py', 'local.py'])
            self.assertTrue(results[0]['notes'])
            self.assertEqual({p.name: p.read_text(encoding='utf-8') for p in root.iterdir()}, fixtures)


if __name__ == '__main__':
    unittest.main()
