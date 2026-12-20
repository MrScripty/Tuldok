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


    def test_script_adjacent_literal_json_from_parent_join(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root / 'tools'
            tools.mkdir()
            (tools / 'eval.py').write_text(
                'from pathlib import Path\n'
                'frozen = (Path(__file__).parent / "frozen.json").read_text()\n'
                'old_form = Path(__file__).with_name("old.json")\n'
                'link = Path(__file__).parent / "linked.json"\n'
                'missing = Path(__file__).parent / "missing.json"\n'
                'escape = Path(__file__).parent / "../outside.json"\n'
                'abs = Path(__file__).parent / "/outside.json"\n'
                'd = Path(__file__).parent / "directory.json"\n'
                'nested = Path(__file__).parent / "nested/data.json"\n'
                'dynamic = Path(__file__).parent / f"{name}.json"\n'
                'other = Path("unrelated").parent / "unrelated.json"\n'
                'csv = Path(__file__).parent / "other.csv"\n'
                'keyword = Path(__file__, invalid=True).parent / "keyword.json"\n'
                'raise AssertionError("Do not execute any source")\n', encoding='utf-8')
            extras = ('old.json', 'frozen.json', 'other.csv', 'unrelated.json', 'keyword.json')
            for name in extras:
                (tools / name).write_text('not parsed, only located\n', encoding='utf-8')
            (root / 'outside.json').write_text('not a reviewed source', encoding='utf-8')
            (tools / 'linked.json').symlink_to('../outside.json')
            (tools / 'directory.json').mkdir()
            (tools / 'nested').mkdir()
            (tools / 'nested/data.json').write_text('{}', encoding='utf-8')
            env = {key: value for key, value in os.environ.items() if not key.startswith('TULDOK_')}
            env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
            results = []
            for mode in ('api', 'cli'):
                preview = subprocess.run([sys.executable, '-B', '-c', GUARD, mode, 'python', 'tools/eval.py'],
                                         cwd=root, env=env, text=True, capture_output=True, timeout=20)
                self.assertEqual(preview.returncode, 0, preview.stderr)
                self.assertEqual(preview.stderr, '')
                self.assertNotIn(str(root), preview.stdout)
                results.append(json.loads(preview.stdout))
            self.assertEqual(results[0], results[1])
            self.assertEqual(set(results[0]['sources']), {'tools/eval.py', 'tools/frozen.json', 'tools/old.json'})
            notes = '\n'.join(results[0]['notes'])
            for name in ('tools/linked.json', 'tools/missing.json', 'tools/directory.json',
                         'Check the configuration path in tools/eval.py.'):
                self.assertIn(name, notes)
            self.assertNotIn('outside.json', notes)
            self.assertEqual((tools / 'frozen.json').read_text(), 'not parsed, only located\n')

    def test_reviewed_adjacent_json_is_a_change_in_dependency_evidence(self):
        from tuldok_project import dependencies, scripts, snapshot, v1
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'evaluate.py').write_text(
                'from pathlib import Path\nRULES = Path(__file__).parent / "rules.json"\n', encoding='utf-8')
            config = root / 'rules.json'
            config.write_text('{"threshold": 1}\n', encoding='utf-8')
            command = ['python', 'evaluate.py', '{output}']
            reviewed = v1.sources(root, command)['sources']
            self.assertIn('rules.json', reviewed)
            _, definition = scripts.declare('evaluate', command, outputs={'report': 'report.json'}, sources=reviewed)
            definitions = {'environments/cpu': {'kind': 'environment'}}
            code = snapshot.Snapshot('', True, str(root), None, '')
            before, dirty = dependencies.capture(definition, definitions, code)
            self.assertEqual(dirty, set())
            self.assertIn('rules.json', before['files'])
            config.write_text('{"threshold": 2}\n', encoding='utf-8')
            changed, dirty = dependencies.capture(definition, definitions, code)
            self.assertEqual(dependencies.difference(before, changed, dirty), ['rules.json'])


if __name__ == '__main__':
    unittest.main()
