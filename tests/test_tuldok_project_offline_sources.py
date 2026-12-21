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
    argv = tuple(command)
    try:
        print(json.dumps(v1.sources('.', argv)))
    except v1.Error as exc:
        print(exc, file=sys.stderr)
        status = 1
    assert tuple(command) == argv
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


    def test_source_review_accepts_python3_without_selecting_an_interpreter(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('fit.py', 'helper.py'):
                (root / name).write_text(('import helper\n' if name == 'fit.py' else '')
                                         + 'raise AssertionError("do not execute")\n', encoding='utf-8')
            env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1',
                       TULDOK_DATABASE_URL='must not be read')
            cases = [
                (['python3', '-B', '-u', 'fit.py', '--label', 'a b', '--threshold', '-0.5',
                  '--not-a-python-flag'], True),
                (['python3', '-u', '-m', 'fit', '--label', 'a b'], True),
                (['python3', '--', 'fit.py', '--not-a-python-flag'], True),
                (['python3', '--not-a-python-flag', 'fit.py'], False),
                (['python3', '-J', 'fit.py'], False),
                (['python3', '-W', 'ignore', 'fit.py'], False),
                (['python3', '-mfit'], False),
                (['python3', '-c', 'raise AssertionError()'], False),
                (['python3', '-'], False),
                (['python3', '--', '-'], False),
                (['/usr/bin/python3', 'fit.py'], False),
                (['python3.12', 'fit.py'], False),
                (['bash', 'fit.py'], False),
            ]
            for command, valid in cases:
                results = []
                for mode in ('api', 'cli'):
                    with self.subTest(command=command, mode=mode):
                        process = subprocess.run([sys.executable, '-B', '-c', GUARD, mode, *command],
                                                 cwd=root, env=env, text=True, capture_output=True, timeout=20)
                        self.assertEqual(process.returncode, 0 if valid else 1, process.stderr)
                        if valid:
                            self.assertEqual(process.stderr, '')
                            result = json.loads(process.stdout)
                            self.assertEqual(result['sources'], ['fit.py', 'helper.py'])
                            self.assertTrue(any('No interpreter or version was selected' in note
                                                for note in result['notes']))
                            results.append(result)
                        else:
                            self.assertEqual(process.stdout, '')
                            self.assertNotIn('Traceback', process.stderr)
                if valid and len(results) == 2:
                    self.assertEqual(*results)
            self.assertEqual({path.name for path in root.iterdir()}, {'fit.py', 'helper.py'})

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
                'resolved = Path(__file__).resolve().parent / "resolved.json"\n'
                'resolve_keyword = Path(__file__).resolve(strict=True).parent / "resolve-keyword.json"\n'
                'resolve_arg = Path(__file__).resolve(False).parent / "resolve-arg.json"\n'
                'resolve_dynamic = Path(__file__).resolve().parent / name\n'
                'resolve_keyword_path = Path(__file__, invalid=True).resolve().parent / "keyword.json"\n'
                'resolve_other_path = Path("unrelated").resolve().parent / "unrelated.json"\n'
                'resolve_link = Path(__file__).resolve().parent / "resolved-link.json"\n'
                'resolve_escape = Path(__file__).resolve().parent / "../outside.json"\n'
                'raise AssertionError("Do not execute any source")\n', encoding='utf-8')
            extras = ('old.json', 'frozen.json', 'other.csv', 'unrelated.json', 'keyword.json',
                      'resolved.json', 'resolve-keyword.json', 'resolve-arg.json')
            for name in extras:
                (tools / name).write_text('not parsed, only located\n', encoding='utf-8')
            (root / 'outside.json').write_text('not a reviewed source', encoding='utf-8')
            (tools / 'linked.json').symlink_to('../outside.json')
            (tools / 'resolved-link.json').symlink_to('../outside.json')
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
            self.assertEqual(set(results[0]['sources']), {
                'tools/eval.py', 'tools/frozen.json', 'tools/old.json', 'tools/resolved.json'})
            notes = '\n'.join(results[0]['notes'])
            for name in ('tools/linked.json', 'tools/resolved-link.json', 'tools/missing.json', 'tools/directory.json',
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
