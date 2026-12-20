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
