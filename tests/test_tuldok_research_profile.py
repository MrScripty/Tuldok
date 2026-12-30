"""Fresh installation, read-only diagnostics and CPU replay outside the application checkout."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import venv

from scripts import install_research
from tuldok_project import assessment, doctor, environments, snapshot


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / 'scripts/install_research.py'
WHEELS = os.environ.get('TULDOK_TEST_WHEELS')


class Study(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='tu-install-')
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.study = self.base / 'new study'
        self.project = self.study / 'project'
        shutil.copytree(ROOT / 'examples/text-intents', self.study, ignore=shutil.ignore_patterns('__pycache__'))
        home = self.base / 'home'
        home.mkdir()
        self.env = dict(os.environ, HOME=str(home), CUDA_VISIBLE_DEVICES='', GIT_AUTHOR_NAME='Researcher',
                        GIT_COMMITTER_NAME='Researcher', GIT_AUTHOR_EMAIL='test@example.invalid',
                        GIT_COMMITTER_EMAIL='test@example.invalid', PIP_DISABLE_PIP_VERSION_CHECK='1')
        for key in ('PYTHONPATH', 'TULDOK_DATABASE_URL', 'TULDOK_SETTINGS', 'TULDOK_PROJECT_HOME'):
            self.env.pop(key, None)

    def invoke(self, *command, status=0):
        done = subprocess.run(command, cwd=self.study, env=self.env, capture_output=True, text=True, timeout=90)
        self.assertEqual(done.returncode, status, done.stdout + done.stderr)
        return done.stdout if not status else done.stderr + done.stdout

    def commit(self):
        self.invoke('git', 'add', '.')
        self.invoke('git', '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Study')
        return self.invoke('git', 'rev-parse', 'HEAD').strip()

    def publish(self):
        self.invoke('git', 'init', '-q')
        commit = self.commit()
        path = self.project / 'results/routing.csv'
        path.write_text(path.read_text().replace('1855076318cd6f52bc6efa1b116c6c207739a21a', commit))
        return self.commit()


class PrivateImports(Study):
    def test_changed_source_with_same_size_and_timestamp_overrides_private_cache(self):
        checkout = self.base / 'trusted source'
        scripts = checkout / 'scripts'
        scripts.mkdir(parents=True)
        shutil.copy(INSTALLER.with_name('prepare_research_cache.py'), scripts)
        for name in ('local_postgres', 'psycopg'):
            (scripts / f'{name}.py').touch()
        package = checkout / 'tuldok_project'
        package.mkdir()
        for name in ('__init__', '__main__', 'plan'):
            (package / f'{name}.py').touch()
        source = package / 'builds.py'
        source.write_text('value = 10\n')
        original = source.stat()
        profile = self.base / 'profile'
        venv.EnvBuilder(symlinks=True).create(profile / 'runtime')
        python = profile / 'runtime/bin/python'
        trap = self.study / 'tuldok_project.py'
        trap.write_text('raise AssertionError("Imported the working directory")')
        with patch.object(install_research, 'ROOT', checkout), patch.dict(os.environ, PYTHONPATH=str(self.study)):
            options = install_research.private_cache(python, profile)
        cache = profile / 'bytecode'
        entry, = cache.rglob('builds.*.pyc')
        self.assertEqual(int.from_bytes(entry.read_bytes()[4:8], 'little'), 3)

        def value():
            code = 'import sys; sys.path.insert(0, sys.argv[1]); from tuldok_project.builds import value; print(value)'
            return self.invoke(python, '-I', '-B', *options, '-c', code, checkout).strip()

        self.assertEqual(value(), '10')
        source.write_text('value = 20\n')
        os.utime(source, ns=(original.st_atime_ns, original.st_mtime_ns))
        self.assertEqual(value(), '20')
        shutil.rmtree(cache)
        self.assertEqual(value(), '20')
        self.assertFalse(cache.exists())
        self.assertFalse(list(checkout.rglob('*.pyc')))

    def test_failed_preparation_discards_partial_cache_and_uses_normal_imports(self):
        cache = self.base / 'bytecode'
        cache.mkdir()
        (cache / 'partial.pyc').touch()
        with patch.object(subprocess, 'run', side_effect=OSError('disk full')):
            self.assertEqual(install_research.private_cache(sys.executable, self.base), [])
        self.assertFalse(cache.exists())


class Diagnostics(Study):
    def rows(self, **options):
        with patch.dict(os.environ, TULDOK_DATABASE_URL='host=remote.invalid dbname=test password=hidden-value',
                        TULDOK_PROJECT_HOME=str(self.base / 'private')):
            report = doctor.diagnose(self.project, **options)
        self.assertFalse(report['ok'])
        self.assertNotIn('hidden-value', str(report))
        self.assertFalse((self.base / 'private').exists())
        return {row['check']: row for row in report['checks']}

    def test_offline_summary_requires_actual_producer_evidence(self):
        self.invoke('git', 'init', '-q')
        revision = self.commit()
        rows = self.rows(benchmark='routing')
        self.assertFalse(rows['database']['ok'])
        self.assertIsNone(rows['runtime']['ok'])
        self.assertFalse(rows['publication']['ok'])
        self.assertIn('Git history', rows['publication']['action'])
        path = self.project / 'results/routing.csv'
        path.write_text(path.read_text().replace('1855076318cd6f52bc6efa1b116c6c207739a21a', revision))
        self.assertFalse(self.rows(benchmark='routing')['publication']['ok'])
        published = self.commit()
        row = self.rows(benchmark='benchmarks/routing')['publication']
        self.assertTrue(row['ok'])
        self.assertIn(published, row['detail'])
        self.assertIn('not been compared', row['detail'])
        self.assertFalse(self.rows(benchmark='../routing')['publication']['ok'])

    def test_runtime_probe_for_cuda_declaration_uses_only_cpu_metadata(self):
        document = dict(format='tuldok_definition_v1', kind='environment', title='Model', python='3.12',
                        packages={'torch': '2.0'}, device='cuda')
        (self.project / 'environments/model.json').write_text(json.dumps(document))
        with patch.object(environments, 'probe', return_value=({'python': '3.12.0', 'packages': {'torch': '2.0'}},
                                                               [])) as probe:
            self.assertFalse(self.rows(interpreter=sys.executable)['runtime']['ok'])
            self.assertFalse(self.rows(interpreter='python', environment='model')['runtime']['ok'])
            probe.assert_not_called()
            runtime = self.rows(interpreter=sys.executable, environment='model')['runtime']
            probe.assert_called_once_with(sys.executable, dict(document, device='cpu'))
            self.assertTrue(runtime['ok'])
            self.assertIn('cuda unchecked', runtime['detail'])

    def test_no_raw_probe_or_connection_error(self):
        with patch.object(environments, 'probe', return_value=(None, ['private path'])):
            row = self.rows(interpreter=sys.executable)['runtime']
            self.assertFalse(row['ok'])
            self.assertNotIn('private path', str(row))
        with patch.object(environments, 'probe', return_value=({'python': '3.10.0', 'packages': {'numpy': '1.2'}}, [])):
            row = self.rows(interpreter=sys.executable)['runtime']
            self.assertFalse(row['ok'])
            for version in ('3.10', '3.12', '1.2', '2.3.5'):
                self.assertIn(version, row['detail'])

    def test_publication_read_budget_is_enforced(self):
        def oversized(root, name, document, *, read):
            for i in range(34):
                try:
                    read(str(i), 'summary', 10)
                except snapshot.SnapshotError:
                    return 'revision', None, 'missing citation'
            self.fail('Unbounded Git checks')

        with patch.object(assessment, '_published', side_effect=oversized), patch.object(snapshot, 'file_at') as read:
            _, _, problem = assessment.check_publication(self.project, 'routing', {})
            self.assertIn('32', problem)
            self.assertEqual(read.call_count, 33)

    def test_invalid_project_and_missing_database_do_not_open_a_store(self):
        (self.project / 'tuldok.json').write_text('[]')
        with patch('tuldok_project.store.open_project') as opening, patch.object(environments, 'probe') as probe:
            self.assertFalse(self.rows(interpreter=sys.executable)['project']['ok'])
            opening.assert_not_called()
            probe.assert_not_called()


@unittest.skipUnless(WHEELS and sys.version_info[:2] == (3, 12), 'Supply TULDOK_TEST_WHEELS on Python 3.12.')
class FreshProfile(Study):
    def test_offline_install_diagnosis_replay_and_service_restart(self):
        self.publish()
        profile = self.base / 'my profile'
        command = [sys.executable, '-I', '-B', INSTALLER, '--directory', profile, '--wheels']
        empty = self.base / 'empty'
        empty.mkdir()
        self.assertIn('No database was created', self.invoke(*command, empty, status=1))
        self.assertFalse(profile.exists())
        self.invoke(*command, WHEELS)
        tu = profile / 'bin/tu'
        self.addCleanup(self.stop_if_running, tu)
        self.assertTrue(list((profile / 'bytecode').rglob('builds.*.pyc')))
        self.assertEqual(profile.stat().st_mode & 0o077, 0)
        self.assertEqual(tu.stat().st_mode & 0o777, 0o700)
        self.assertIn('never replaced', self.invoke(*command, WHEELS, status=1))
        self.assertIn('outside Git', self.invoke(sys.executable, '-I', '-B', INSTALLER, '--directory',
                                                self.study / 'bad', '--wheels', WHEELS, status=1))
        self.assertFalse((self.study / 'bad').exists())
        self.invoke(sys.executable, '-I', '-m', 'venv', self.base / 'cpu')
        cpu = self.base / 'cpu/bin/python'
        check = [tu, 'doctor', 'project', '--benchmark', 'routing', '--interpreter', cpu, '--json']
        self.assertIn('numpy is not installed', self.invoke(*check, status=1))
        self.assertEqual(json.loads(self.invoke(tu, 'home', '--json'))['projects'], 0)
        self.invoke(cpu, '-I', '-m', 'pip', 'install', '--no-index', '--find-links', WHEELS, 'numpy==2.3.5')
        trap = self.study / 'metadata.py'
        trap.write_text('raise AssertionError("project code ran during setup")')
        self.env.update(PYTHONPATH=str(self.study), TULDOK_DATABASE_URL='unusable', TULDOK_PROJECT_HOME='unusable',
                        TULDOK_SETTINGS='unusable')
        self.assertTrue(json.loads(self.invoke(*check))['ok'])
        trap.unlink()
        self.assertEqual(list((profile / 'products').iterdir()), [])
        self.invoke(tu, 'connect', 'project', 'cpu', cpu)
        self.assertIn('8 runs succeeded', self.invoke(tu, 'build', 'project', '--all', '--yes'))
        checked = json.loads(self.invoke(tu, 'doctor', 'project', '--check-run-paths', '--json'))
        self.assertTrue(any(row['check'] == 'run_paths' and row['ok'] for row in checked['checks']))
        result = self.invoke(tu, 'assess', 'project', 'routing')
        self.assertIn('12 statistics, 0 differences', result)
        self.assertIn('8/9 passed', result)
        self.invoke(tu, 'profile', 'stop')
        self.assertNotIn('returned non-zero', self.invoke(tu, 'profile', 'status', status=1))
        rows = json.loads(self.invoke(*check, status=1))['checks']
        self.assertEqual([row['check'] for row in rows if not row['ok']], ['database'])
        self.invoke(tu, 'profile', 'start')
        self.assertIn('0 steps to build', self.invoke(tu, 'plan', 'project', '--all'))
        self.assertEqual(self.invoke('git', 'status', '--porcelain'), '')

    def stop_if_running(self, tu):
        if subprocess.run([tu, 'profile', 'status'], env=self.env, capture_output=True).returncode == 0:
            self.invoke(tu, 'profile', 'stop')
