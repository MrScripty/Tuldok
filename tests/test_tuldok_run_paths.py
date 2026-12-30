"""Check a candidate project copy without opening, rebinding or changing it."""
import json
import os
import shutil
import subprocess
import sys
import uuid
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from tuldok_project import doctor, store


class RunPaths(BuildCase):
    def check_paths(self, expected):
        report = doctor.diagnose(self.folder, check_run_paths=True)
        [row] = [r for r in report['checks'] if r['check'] == 'run_paths']
        self.assertIs(row['ok'], expected, report)
        self.assertNotIn(str(self.temporary), str(row))
        return row['detail']

    def test_empty_history_and_two_homes(self):
        self.assertIn('No recorded runs', self.check_paths(False))
        self.assertTrue(self.build('datasets/numbers')['ok'])
        self.assertIn('1 run', self.check_paths(True))
        before = self.runs()
        new = self.temporary / 'new'
        with patch.dict(os.environ, TULDOK_PROJECT_HOME=str(new)):
            self.assertIn('2 outside', self.check_paths(False))
            self.assertFalse(new.exists())
            self.assertTrue(self.build('recipes/fit-a')['ok'])
            self.assertIn('2 outside', self.check_paths(False))
        self.assertIn('2 outside', self.check_paths(False))
        self.assertIn(before[0]['id'], [r['id'] for r in self.runs()])

    def test_missing_output_and_link_to_a_copy(self):
        self.assertTrue(self.build('datasets/numbers')['ok'])
        output = self.home / self.project_id / 'runs' / self.runs()[0]['id'] / 'output'
        elsewhere = output.rename(self.temporary / 'elsewhere')
        self.assertIn('1 missing', self.check_paths(False))
        output.symlink_to(elsewhere, target_is_directory=True)
        try:
            self.assertIn('1 linked', self.check_paths(False))
        finally:
            output.unlink()
            elsewhere.rename(output)
        self.check_paths(True)

    def test_existing_directory_for_the_wrong_run_is_not_a_copy(self):
        self.assertTrue(self.build('recipes/fit-a')['ok'])
        first, second = self.runs()
        with self.opened() as project:
            project._execute('UPDATE {schema}.products SET directory = %s WHERE run_id = %s',
                             (str(self.home / self.project_id / 'runs' / first['id'] / 'output'), second['id']))
        self.assertIn('1 mismatched', self.check_paths(False))

    def test_missing_schema_is_not_created(self):
        import psycopg

        manifest = self.folder / 'tuldok.json'
        project_id = uuid.uuid4().hex
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_bytes()), id=project_id)))
        self.addCleanup(store.drop_project, project_id)
        self.assertIn('Cannot read recorded locations', self.check_paths(False))
        with psycopg.connect(os.environ['TULDOK_DATABASE_URL']) as connection:
            schema, = connection.execute('SELECT to_regnamespace(%s)', ('project_' + project_id,)).fetchone()
        self.assertIsNone(schema)

    def test_cli_does_not_bind_the_new_checkout(self):
        self.assertTrue(self.build('datasets/numbers')['ok'])
        copy = self.temporary / 'copy'
        shutil.copytree(self.root, copy)
        args = [sys.executable, '-m', 'tuldok_project', 'doctor', '--check-run-paths', '--json']

        def cli(*extra):
            return subprocess.run([*args, *extra], capture_output=True, text=True, timeout=20)

        self.assertEqual(cli().returncode, 2)
        done = cli(copy / 'project')
        self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
        self.assertIn('run_paths', {item['check'] for item in json.loads(done.stdout)['checks']})
        with patch.dict(os.environ, TULDOK_PROJECT_HOME=str(self.temporary / 'new')):
            self.assertEqual(cli(copy / 'project').returncode, 1)
        self.assertEqual(len(self.runs()), 1)
