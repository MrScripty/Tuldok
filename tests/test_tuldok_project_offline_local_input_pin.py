"""One explicitly selected authored fixture uses the normal local-input pin format."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tuldok_project import integrity, local_inputs
from tuldok_project.errors import ProjectError

ROOT = Path(__file__).resolve().parents[1]


class OfflineLocalInputPin(unittest.TestCase):
    def test_matches_trial_pin_without_driver_backend_or_scan(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'inputs').mkdir()
            content = b'fixed input bundle\x00\xff'
            file = root / 'inputs/fixture.bin'
            file.write_bytes(content)
            code = r'''
import importlib.abc, json, os, socket, subprocess, sys
class RefuseDriver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith(('psycopg', 'tuldok_project.store')):
            raise AssertionError('Pinning must not load a configured project or PostgreSQL driver')
sys.meta_path.insert(0, RefuseDriver())

def refuse(*args, **kwargs):
    raise AssertionError('An authored file pin must not launch, connect or scan')
subprocess.Popen = socket.socket.connect = refuse
from tuldok_project import local_inputs
os.listdir = refuse
cwd = os.getcwd()
print(json.dumps({
    'author': local_inputs.pin_project_file(cwd, 'inputs/fixture.bin'),
    'trial': local_inputs.pin(['python', 'script.py', '{env.DATA}'], {'DATA': cwd + '/inputs/fixture.bin'}),
}))
'''
            run = subprocess.run([sys.executable, '-B', '-c', code], cwd=root, text=True, capture_output=True,
                                 env={**os.environ, 'PYTHONPATH': str(ROOT), 'DATA': '/unrelated-ambient'},
                                 timeout=20)
            self.assertEqual(run.returncode, 0, run.stderr)
            expected = 'file:' + hashlib.sha256(content).hexdigest()
            self.assertEqual(json.loads(run.stdout), {'author': expected, 'trial': {'DATA': expected}})
            self.assertNotIn(str(root), run.stdout + run.stderr)
            self.assertEqual(list((root / 'inputs').iterdir()), [file])

    def test_refuses_invalid_routes_and_nonregular_or_oversize_files_without_path_echo(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            root = home / 'project'
            root.mkdir()
            outside = home / 'outside'
            outside.mkdir()
            (outside / 'secret').write_text('not eligible')
            (root / 'leaf-link').symlink_to(outside / 'secret')
            (root / 'dir-link').symlink_to(outside, target_is_directory=True)
            (root / 'directory').mkdir()
            os.mkfifo(root / 'pipe')
            with (root / 'big').open('wb') as file:
                file.truncate(local_inputs.PROJECT_FILE_PIN_LIMIT + 1)
            for value in ('../outside/secret', str(outside / 'secret'), 'leaf-link', 'dir-link/secret',
                          'directory', 'pipe', 'big', 'missing', './leaf', 'x//y', 'x\\y', '\udcff',
                          'x\nsecret', 'x\u202ey', 'x' * 513, None):
                with self.subTest(value=value), self.assertRaises(ProjectError) as caught:
                    local_inputs.pin_project_file(root, value)
                self.assertEqual(caught.exception.code, 'invalid')
                self.assertNotIn(str(home), str(caught.exception))
                self.assertFalse(caught.exception.files)

    def test_accepts_exact_limit_and_refuses_mid_read_replacement(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / 'sample'
            file.write_bytes(b'abc')
            with mock.patch.object(local_inputs, 'PROJECT_FILE_PIN_LIMIT', 3):
                self.assertEqual(local_inputs.pin_project_file(root, 'sample'),
                                 'file:' + hashlib.sha256(b'abc').hexdigest())
            digest = integrity._stream_digest

            def replace_after_read(*args, **kwargs):
                result = digest(*args, **kwargs)
                replacement = root / 'replacement'
                replacement.write_bytes(b'xyz')
                replacement.replace(file)
                return result

            with mock.patch.object(integrity, '_stream_digest', side_effect=replace_after_read):
                with self.assertRaises(ProjectError) as caught:
                    local_inputs.pin_project_file(root, 'sample')
                self.assertEqual(caught.exception.code, 'invalid')
            self.assertEqual(local_inputs.pin_project_file(root, 'sample'),
                             'file:' + hashlib.sha256(b'xyz').hexdigest())

    def test_refuses_growth_after_initial_size_and_detects_in_place_edits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / 'sample'
            file.write_bytes(b'abc')
            fstat = os.fstat
            calls = 0

            def change_after_open(fd):
                nonlocal calls
                stat = fstat(fd)
                calls += 1
                if calls == 1:
                    file.write_bytes(b'abcde')
                return stat

            with mock.patch.object(os, 'fstat', side_effect=change_after_open), \
                 mock.patch.object(local_inputs, 'PROJECT_FILE_PIN_LIMIT', 3):
                with self.assertRaises(ProjectError) as grew:
                    local_inputs.pin_project_file(root, 'sample')
            self.assertEqual(grew.exception.code, 'invalid')
            self.assertEqual(calls, 1)  # A live byte cap stops before the final identity read.
            calls = 0

            def edit_after_open(fd):
                nonlocal calls
                stat = fstat(fd)
                calls += 1
                if calls == 1:
                    file.write_bytes(b'edcba')  # Same name, inode and length.
                return stat

            with mock.patch.object(os, 'fstat', side_effect=edit_after_open):
                with self.assertRaises(ProjectError) as changed:
                    local_inputs.pin_project_file(root, 'sample')
            self.assertEqual(changed.exception.code, 'invalid')
            self.assertEqual(calls, 2)

    def test_ordinary_absolute_binding_remains_separate_and_retains_refusals(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / 'input'
            file.write_text('before')
            command = ['python', 'source.py', '{env.DATA}']
            expected = local_inputs.pin(command, {'DATA': str(file)})
            local_inputs.verify(expected, {'DATA': str(file)})
            file.write_text('after')
            with self.assertRaises(ProjectError) as changed:
                local_inputs.verify(expected, {'DATA': str(file)})
            self.assertEqual(changed.exception.code, 'stale')
            with self.assertRaises(ProjectError) as missing:
                local_inputs.pin(command, {})
            self.assertEqual(missing.exception.code, 'invalid')
            self.assertEqual(local_inputs.pin(command, {'DATA': str(root)})['DATA'],
                             'tree:' + integrity.tree_digest(root))

    def test_build_reselection_advice_only_for_an_unusable_absolute_pin_selection(self):
        with tempfile.TemporaryDirectory() as temp:
            code = r'''
import contextlib, io, os, socket, subprocess, sys, types
from pathlib import Path
from unittest import mock

def refuse(*args, **kwargs):
    raise AssertionError('No connection, process or plan/run persistence is allowed.')

for name in ('psycopg', 'psycopg.sql', 'psycopg.types', 'psycopg.types.json', 'psycopg.conninfo'):
    sys.modules[name] = types.ModuleType(name)
driver = sys.modules['psycopg']
driver.connect, driver.Error = refuse, type('DriverError', (Exception,), {})
sys.modules['psycopg.conninfo'].conninfo_to_dict = refuse
sys.modules['psycopg.types.json'].Json = sys.modules['psycopg.types.json'].Jsonb = refuse
socket.socket.connect = subprocess.Popen = refuse
from tuldok_project import __main__ as cli, builds, documents, integrity, local_inputs, plan, store

target = 'steps/gpu-one'
fixture = Path(sys.argv[1]) / 'tests/fixtures/tuldok_project/buildable/project'
definitions = {f'{p.parent.name}/{p.stem}': documents.decode(p.read_bytes()) for p in fixture.glob('*/*.json')}
command = definitions[target]['run']['command']
command.append('{env.DATA}')
selected = Path.cwd() / 'private-fixture-selection'
restored = selected.with_name('private-fixture-reselected')
selected.write_bytes(b'inert pinned contents')
pins = definitions[target]['run']['local_inputs'] = local_inputs.pin(command, {'DATA': str(selected)})
restored.write_bytes(selected.read_bytes())
selected.unlink()
made = plan.make_plan(definitions, [target], local={'environments/test-python': 'ready'})
project = types.SimpleNamespace(_execute=refuse, close=lambda: None)
base = 'Check DATA. Use a readable regular file or directory without symbolic links.'
advice = ' On the authorized machine, reselect an absolute path with the same pinned contents.'

def check_error(check, code, message):
    try:
        check()
    except store.ProjectError as error:
        assert (error.code, str(error), error.files, error.references, error.problems) == (code, message, [], [], [])
    else:
        raise AssertionError('Expected a refusal.')

with (mock.patch.object(store, 'open_project', return_value=project),
      mock.patch.object(plan, 'review', return_value=made),
      mock.patch.object(builds, 'opened', return_value=contextlib.nullcontext(project)) as opened,
      mock.patch.object(builds, '_reserve_code', return_value=lambda: types.SimpleNamespace(commit=None)),
      mock.patch.object(builds._Build, 'bind_direct', side_effect=refuse),
      mock.patch.object(sys, 'stdin', io.StringIO('y\n')),
      mock.patch.object(integrity, 'file_digest', side_effect=refuse),
      contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err):
    status = cli.main(['build', '.', target, '--env', 'DATA=' + str(selected), '--database-url', 'stub-only'])
assert (status, err.getvalue()) == (1, base + advice + '\n')
assert 'Build this?' in out.getvalue() and 'start  ' not in out.getvalue()
assert str(selected) not in (out.getvalue() + err.getvalue())
opened.assert_called_once()  # one reservation seam, no later plan/run write
with mock.patch.dict(os.environ, DATA=str(restored)):
    missing = 'Supply --env DATA=ABSOLUTE_PATH for the local input {env.DATA}.'
    for values in ({}, {'DATA': 'relative'}):
        check_error(lambda: local_inputs.verify(pins, values), 'invalid', missing)
gone = {'DATA': str(selected)}
check_error(lambda: local_inputs.pin(command, gone), 'invalid', base)
check_error(lambda: local_inputs.verify(pins, gone), 'invalid', base + advice)
values = {'DATA': str(restored)}
with mock.patch.object(integrity, 'file_digest', side_effect=PermissionError) as digest:
    check_error(lambda: local_inputs.verify(pins, values), 'invalid', base + advice)
    digest.assert_called_once_with(str(restored))
local_inputs.verify(pins, values)
restored.write_bytes(b'different')
check_error(lambda: local_inputs.verify(pins, values), 'stale',
            'Local input DATA differs. Restore the pinned data or start a new trial.')
'''
            run = subprocess.run([sys.executable, '-B', '-c', code, str(ROOT)], cwd=temp, text=True,
                                 capture_output=True, env={**os.environ, 'PYTHONPATH': str(ROOT)}, timeout=20)
            self.assertEqual(run.returncode, 0, run.stderr)
