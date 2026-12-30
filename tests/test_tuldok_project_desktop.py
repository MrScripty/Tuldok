"""The local desktop keeps selection, login and sharing outside the browser API."""
import gc
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock
import urllib.error
import urllib.request
import uuid
import weakref

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tuldok_project import builds, check, dependencies, desktop, desktop_git, environments, local, plan, snapshot, store

BUILDABLE = Path(__file__).resolve().parent / 'fixtures/tuldok_project/buildable'


class Projects(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / 'new study'
        changed = mock.patch.dict(os.environ, {local.HOME_VARIABLE: str(self.root / 'private'),
                                  'GIT_AUTHOR_NAME': 'Test Researcher', 'GIT_COMMITTER_NAME': 'Test Researcher',
                                  'GIT_AUTHOR_EMAIL': 'a@example.invalid', 'GIT_COMMITTER_EMAIL': 'a@example.invalid'})
        changed.start()
        self.addCleanup(changed.stop)

    def test_export_review_distinguishes_cited_history_ignored_data_and_the_reviewed_head(self):
        source = Path(__file__).resolve().parents[1] / 'examples' / 'text-intents'
        shutil.copytree(source, self.repo, ignore=shutil.ignore_patterns('__pycache__'))
        project = self.repo / 'project'
        desktop_git.initialize(self.repo)

        def commit(message):
            subprocess.run(['git', 'add', '.'], cwd=self.repo, check=True)
            subprocess.run(['git', 'commit', '-qm', message], cwd=self.repo, check=True)
            return snapshot.head(self.repo)

        summary = project / 'results/routing.csv'
        original = summary.read_text()
        summary.unlink()
        source_revision = commit('Study source')
        summary.write_text(original)
        commit('Unreachable citations')
        _, issues = desktop_git.sharing_review(project)
        self.assertIn('unavailable', issues[0])
        preview = desktop_git.preview(project, snapshot.head(project), ['warn ' + str(i) for i in range(8)])
        for phrase in ('warn 7', 'project/results/routing.csv', 'classify.py', 'own interpreter', 'deleted files'):
            self.assertIn(phrase, preview)
        summary.write_text(original.replace(original.splitlines()[1].split(',')[-2], source_revision))
        revision = commit('Cite the source in this history')
        self.assertEqual(desktop_git.sharing_review(project), (revision, []))
        self.assertIn('snapshot omits', desktop_git.sharing_review(project, current_only=True)[1][0])
        (self.repo / '.gitignore').write_text('training/\n')
        subprocess.run(['git', 'rm', '-qr', '--cached', 'training'], cwd=self.repo, check=True)
        commit('The data is ignored')
        self.assert_unsharable('datasets/training.*training.*external')
        with self.assertRaisesRegex(ValueError, 'revision changed'):
            desktop_git.bundle(project, self.root / 'out.bundle', reviewed_revision=revision)
        self.assertFalse((self.root / 'out.bundle').exists())

    def test_every_selected_code_path_must_travel_with_both_exports(self):
        project = desktop.create_project(self.repo, 'Study')
        manifest = project / 'tuldok.json'
        doc = json.loads(manifest.read_text())
        doc['code_paths'] = ['src', 'local-extra']
        manifest.write_text(json.dumps(doc))
        (self.repo / 'src').mkdir()
        (self.repo / 'src/model.py').write_text('scale = 1')
        (self.repo / 'local-extra').mkdir()
        private = self.repo / 'local-extra/private.txt'
        private.write_text('private')
        (self.repo / '.gitignore').write_text('/local-extra/\n')
        subprocess.run(['git', 'add', '.'], cwd=self.repo, check=True)
        subprocess.run(['git', 'commit', '-qm', 'Study'], cwd=self.repo, check=True)
        for current in (True, False):
            with self.subTest(snapshot=current):
                archive = self.root / f'{current}.bundle'
                with self.assertRaisesRegex(ValueError, 'code_paths.*local-extra'):
                    desktop_git.sharing_review(project, current_only=current)
                with self.assertRaisesRegex(ValueError, 'code_paths.*local-extra'):
                    desktop_git.bundle(project, archive, current_only=current)
                self.assertFalse(archive.exists())

        doc['code_paths'] = ['src']
        manifest.write_text(json.dumps(doc))
        (project / 'datasets').mkdir()
        (project / 'datasets/external.json').write_text(json.dumps({
            'format': 'tuldok_definition_v1', 'kind': 'dataset', 'title': 'External',
            'run': {'step': 'import', 'settings': {'source': str(private), 'rights': 'By permission.'}},
        }))
        desktop_git.commit_project(project, desktop_git.project_changes(project), 'Separate external input')
        for current in (True, False):
            with self.subTest(snapshot=current):
                revision, warnings = desktop_git.sharing_review(project, current_only=current)
                self.assertIn('external data', ' '.join(warnings))
                archive = self.root / f'{current}.bundle'
                desktop_git.bundle(project, archive, current_only=current, reviewed_revision=revision)
                peer = self.root / f'peer-{current}'
                subprocess.run(['git', 'clone', '-q', archive, peer], check=True, timeout=15)
                self.assertFalse((peer / 'local-extra').exists())
                report = check.check_folder(peer / 'project')
                self.assertTrue(report.ok, report.problems)
                prepared = snapshot.prepare(peer, report.project['code_paths'], home=self.root / f'home-{current}')
                self.assertEqual((Path(prepared.code_root) / 'src/model.py').read_text(), 'scale = 1')

    def numbers_fixture(self):
        shutil.copytree(BUILDABLE, self.repo)
        desktop_git.initialize(self.repo)
        manifest = self.repo / 'project/tuldok.json'
        doc = dict(json.loads(manifest.read_text()), id=uuid.uuid4().hex)
        manifest.write_text(json.dumps(doc))
        return self.repo / 'project/datasets/numbers.json'

    def build_numbers(self, control, script='make_data.py'):
        self.build_recipients(control, script, 'datasets/numbers', 'numbers.json',
                              {'numbers': [-0.524071, 0.088458, -0.26009, 0.20784, 0.251441, -0.868942]})

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_rebuildable_history_must_include_declared_scripts(self):
        dataset = self.numbers_fixture()
        doc = dict(json.loads(dataset.read_text()), earlier_work={'rebuild': 'yes'})
        dataset.write_text(json.dumps(doc))
        attributes = self.repo / '.gitattributes'
        attributes.write_text('code/make_data.py export-ignore\n')
        self.commit_fixture('Exclude a required historical source')
        self.assert_unsharable('datasets/numbers.*make_data.py.*export-ignore')
        attributes.unlink()
        self.commit_fixture('Include the historical source')
        self.build_numbers('earlier')

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_ignored_required_script_blocks_both_exports(self):
        self.numbers_fixture()
        ignore = self.repo / '.gitignore'
        ignore.write_text('/code/make_data.py\n')
        self.commit_fixture('Only the author has the script')
        self.assertTrue((self.repo / 'code/make_data.py').is_file())
        self.assert_unsharable('datasets/numbers.*make_data.py.*[Cc]ommit')
        ignore.unlink()
        self.commit_fixture('Track the required script')
        self.build_numbers('ignored')

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_linked_sources_need_their_archive_targets(self):
        dataset = self.numbers_fixture()
        code = self.repo / 'code'
        (code / 'src').mkdir()
        for name in ('make_data.py', 'common.py'):
            shutil.copyfile(code / name, code / 'src' / name)
        (code / 'scripts').symlink_to('src')
        doc = json.loads(dataset.read_text())
        doc['run']['sources'] = ['scripts/make_data.py', 'scripts/common.py']
        doc['run']['command'][1] = 'scripts/make_data.py'
        dataset.write_text(json.dumps(doc))
        attributes = self.repo / '.gitattributes'
        attributes.write_text('code/src/make_data.py export-ignore\n')
        self.commit_fixture('Exclude the target under a linked directory')
        self.assert_unsharable('datasets/numbers.*scripts/make_data.py.*export-ignore')
        attributes.unlink()
        self.commit_fixture('Include the target')
        self.build_numbers('linked-sources', 'scripts/make_data.py')

    def exercise_directory(self, linked, *, interpreter=None):
        dataset = self.numbers_fixture()
        code = self.repo / 'code'
        (code / 'src').mkdir()
        for filename in ('make_data.py', 'common.py'):
            shutil.copyfile(code / filename, code / 'src' / filename)
        name = 'scripts' if linked else 'src'
        if linked:
            (code / name).symlink_to('src')
        doc = json.loads(dataset.read_text())
        doc['run']['sources'] = [name]
        script = name + '/make_data.py'
        doc['run']['command'][1] = script
        if interpreter:
            doc['run']['command'][:2] = [interpreter, '-u', script]
        dataset.write_text(json.dumps(doc))
        attributes = self.repo / '.gitattributes'
        for pattern in ('*.py', 'make_data.py'):
            attributes.write_text(f'code/src/{pattern} export-ignore\n')
            self.commit_fixture('Omit ' + pattern)
            self.assert_unsharable(f'datasets/numbers.*{name}.*export-ignore')
        attributes.write_text('code/src/*.private export-ignore\n')
        self.commit_fixture('Deliver the runnable directory')
        self.build_numbers(name, script)

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_versioned_python_entry_point(self):
        self.exercise_directory(False, interpreter=f'python{sys.version_info.major}.{sys.version_info.minor}')

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_absolute_python_entry_point_via_link(self):
        self.exercise_directory(True, interpreter=sys.executable)

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_archive_search_prefix_is_one_dependency_in_capture_and_each_export(self):
        dataset = self.numbers_fixture()
        doc = json.loads(dataset.read_text())
        doc['run'].update(command=['python', '-m', 'exp.make-data', '{output}'], sources=['src'],
                          env={'PYTHONPATH': 'src/code.bin/lib/python'})
        dataset.write_text(json.dumps(doc))
        src = self.repo / 'code/src'
        src.mkdir()
        (src / 'other.py').touch()
        with zipfile.ZipFile(src / 'code.bin', 'w') as archive:
            archive.writestr('lib/python/exp/__init__.py', 'N=123\n')
            archive.writestr('lib/python/exp/make-data.py',
                             'from . import N\nimport pathlib,json,sys\n'
                             'pathlib.Path(sys.argv[1],"numbers.json").write_text(json.dumps({"numbers":[N]*6}))\n')
        attributes = self.repo / '.gitattributes'
        attributes.write_text('code/src/code.bin export-ignore\n')
        self.commit_fixture('Omit a Python archive with an internal prefix')
        self.assert_unsharable('datasets/numbers.*src/code.bin.*export-ignore')
        attributes.unlink()
        self.commit_fixture('Include the archive')
        self.build_recipients('archive', 'src/code.bin', 'datasets/numbers', 'numbers.json', {'numbers': [123] * 6})

    def test_ignored_initializer_does_not_enter_committed_module_lookup(self):
        dataset = self.numbers_fixture()
        doc = json.loads(dataset.read_text())
        doc['run'].update(command=['python', '-m', 'src.generate'], sources=['src'])
        dataset.write_text(json.dumps(doc))
        src = self.repo / 'code/src'
        src.mkdir()
        (src / 'generate.py').touch()
        (src / '.gitignore').write_text('__init__.py\n')
        self.commit_fixture('Namespace package with ignored local initializer')
        code = snapshot.prepare(self.repo / 'code', home=self.root / 'home')
        definitions = {'environments/test-python': {'kind': 'environment'}}
        initial = dependencies.capture(doc, definitions, code)
        (src / '__init__.py').write_text('raise AssertionError()\n')
        self.assertEqual(initial, dependencies.capture(doc, definitions, code))
        for current in (True, False):
            desktop_git.bundle(self.repo / 'project', self.root / f'{current}.bundle', current_only=current)

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_module_search_path_packages_and_wrapped_scripts(self):
        dataset = self.numbers_fixture()
        package = self.repo / 'code/src/exp'
        package.mkdir(parents=True)
        (package / '__init__.py').write_text('N = 123\n')
        script = ('from . import N\nimport json, pathlib, sys\n'
                  'pathlib.Path(sys.argv[1], "numbers.json").write_text(json.dumps({"numbers": [N] * 6}))\n')
        for name in ('make-data.py', 'generate.py', '__main__.py'):
            (package / name).write_text(script)
        attributes = self.repo / '.gitattributes'
        doc = json.loads(dataset.read_text())
        for command, path, excluded in [
                (['python', '-m', 'exp.generate'], 'src', 'generate.py'),
                (['python', '-m', 'exp.generate'], './src', '__init__.py'),
                (['python', '-m', 'src.exp.make-data'], '', 'make-data.py'),
                (['env', '-u', 'PYTHONHOME', 'python3', 'src/exp/generate.py'], '', 'generate.py'),
                (['env', '--unset=PYTHONHOME', 'PYTHONPATH=src', 'python', '-m', 'exp'], '', '__main__.py'),
                (['python', '-m', 'exp.make-data'], 'src', 'make-data.py')]:
            with self.subTest(command=command, excluded=excluded):
                doc['run'].update(command=command + ['{output}'], sources=['src'], env={'PYTHONPATH': path})
                dataset.write_text(json.dumps(doc))
                attributes.write_text(f'code/src/exp/{excluded} export-ignore\n')
                self.commit_fixture('Omit a required Python entry point or initializer')
                self.assert_unsharable(f'datasets/numbers.*src/exp/{excluded}.*export-ignore')
                code = snapshot.prepare(self.repo / 'code', home=self.root / 'home')
                with self.assertRaisesRegex(snapshot.SnapshotError, f'src/exp/{excluded}'):
                    dependencies.capture(doc, {'environments/test-python': {'kind': 'environment'}}, code)
        attributes.unlink()
        self.commit_fixture('Include the package and its initializer')
        self.build_recipients('package', 'src/exp/make-data.py', 'datasets/numbers',
                              'numbers.json', {'numbers': [123] * 6})

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_python_search_cannot_supply_a_missing_main_from_another_package(self):
        dataset = self.numbers_fixture()
        doc = json.loads(dataset.read_text())
        doc['run'].update(command=['python', '-m', 'exp', '{output}'], sources=['exp'],
                          env={'PYTHONPATH': 'helpers.zip:later'})
        dataset.write_text(json.dumps(doc))
        root = self.repo / 'code'
        (root / 'exp').mkdir()
        (root / 'exp/__init__.py').write_text('N = 123\n')
        script = ('from . import N\nimport pathlib,json,sys\n'
                  'pathlib.Path(sys.argv[1],"numbers.json").write_text(json.dumps({"numbers":[N]*6}))\n')
        for variant in ('unrelated', 'archive', 'directory'):
            with self.subTest(variant=variant):
                with zipfile.ZipFile(root / 'helpers.zip', 'w') as archive:
                    archive.writestr('utils.py', 'raise RuntimeError()')
                    if variant == 'archive':
                        archive.writestr('exp/__init__.py', 'N = 456')
                        archive.writestr('exp/__main__.py', script)
                if variant == 'directory':
                    (root / 'later/exp').mkdir(parents=True)
                    (root / 'later/exp/__init__.py').write_text('N = 789')
                    (root / 'later/exp/__main__.py').write_text(script)
                self.commit_fixture(variant)
                self.assert_unsharable('datasets/numbers.*exp/__main__.py')
                code = snapshot.prepare(root, home=self.root / 'home')
                with self.assertRaisesRegex(snapshot.SnapshotError, 'exp/__main__.py'):
                    dependencies.capture(doc, {'environments/test-python': {'kind': 'environment'}}, code)
        (root / 'exp/__main__.py').write_text(script)
        self.commit_fixture('Repair the selected package')
        code = snapshot.prepare(root, home=self.root / 'home')
        evidence, _ = dependencies.capture(doc, {'environments/test-python': {'kind': 'environment'}}, code)
        self.assertIn('helpers.zip', evidence['files'])
        self.build_recipients('selected', 'exp/__main__.py', 'datasets/numbers', 'numbers.json', {'numbers': [123] * 6})

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_zip_namespace_requires_an_importable_directory(self):
        dataset = self.numbers_fixture()
        doc = json.loads(dataset.read_text())
        doc['run'].update(command=['python', '-m', 'exp', '{output}'], sources=[],
                          env={'PYTHONPATH': 'app.zip/lib'})
        dataset.write_text(json.dumps(doc))
        path = self.repo / 'code/app.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('lib/exp/__main__.py', 'import json,pathlib,sys\n'
                             'pathlib.Path(sys.argv[1],"numbers.json").write_text(json.dumps({"numbers":[123]*6}))\n')
        self.commit_fixture('The entry has no importable parent')
        self.assert_unsharable('datasets/numbers.*app.zip')
        with zipfile.ZipFile(path, 'a') as archive:
            archive.mkdir('lib/exp/')
        self.commit_fixture('Add the namespace directory')
        self.build_recipients('namespace', 'app.zip', 'datasets/numbers', 'numbers.json', {'numbers': [123] * 6})

    def test_archive_entry_requires_a_runnable_package_in_search_order(self):
        self.repo.mkdir()
        later = self.repo / 'later/exp'
        later.mkdir(parents=True)
        (later / '__init__.py').touch()
        (later / '__main__.py').touch()
        (later / 'run.py').touch()
        with zipfile.ZipFile(self.repo / 'lib.bin', 'w') as archive:
            archive.writestr('modules/exp/__init__.py', 'raise RuntimeError()')
        for module in ('exp', 'exp.run'):
            with self.subTest(module=module):
                command = ['python', '-m', module]
                with self.assertRaises(snapshot.SnapshotError):
                    list(dependencies.command_files(command, self.repo, 'lib.bin/modules:later'))
                paths = list(dependencies.command_files(command, self.repo, 'later:lib.bin/modules'))
                self.assertIn('lib.bin', paths)
                self.assertIn('later/exp/__init__.py', paths)

    def test_unresolved_local_package_and_ambiguous_env_wrappers_are_refused(self):
        self.repo.mkdir()
        (self.repo / 'pkg').mkdir()
        (self.repo / 'pkg/__init__.py').write_text('raise RuntimeError()')
        for command in (['python', '-m', 'pkg'], ['python', '-m', 'pkg.missing'],
                        ['env', '-S', 'python pkg/run.py'], ['env', '-C', 'pkg', 'python', 'run.py']):
            with self.subTest(command=command), self.assertRaises(snapshot.SnapshotError):
                list(dependencies.command_files(command, self.repo))
        self.assertEqual(list(dependencies.command_files(
            ['env', '-uPYTHONPATH', 'python', '-m', 'installed'], self.repo, '../outside')), [])

    def test_python_search_order_matches_interpreter_options_and_env_wrappers(self):
        self.repo.mkdir()
        (self.repo / 'src').mkdir()
        for name in ('tool.py', 'src/tool.py'):
            (self.repo / name).touch()
        for prefix, path, expected in (
                (['python'], 'src', ['tool.py']),
                (['python', '-P'], 'src', ['src/tool.py']),
                (['python', '-BP'], 'src:.', ['src/tool.py']),
                (['python', '-P'], ':src', ['tool.py']),
                (['python', '-P'], 'src:', ['src/tool.py']),
                (['python', '-P'], '', []),
                (['env', 'PYTHONSAFEPATH=0', 'python'], 'src', ['src/tool.py']),
                (['env', 'PYTHONSAFEPATH=1', 'env', '-uPYTHONSAFEPATH', 'python'], 'src', ['tool.py']),
                (['env', 'PYTHONSAFEPATH=1', 'python', '-E'], 'src', ['tool.py']),
                (['env', '-i', 'PYTHONPATH=src', 'python', '-P'], '', ['src/tool.py']),
                (['python', '-I'], 'src', []), (['python', '-EP'], 'src', [])):
            with self.subTest(prefix=prefix, path=path):
                self.assertEqual(list(dependencies.command_files([*prefix, '-mtool'], self.repo, path)), expected)

    def test_safe_path_excludes_the_shadowing_module_in_both_exports(self):
        dataset = self.numbers_fixture()
        code = self.repo / 'code'
        (code / 'src').mkdir()
        (code / 'src/make_data.py').touch()
        (self.repo / '.gitattributes').write_text('code/src/make_data.py export-ignore\n')
        doc = json.loads(dataset.read_text())
        for flags, env in ((['-BP'], {}), ([], {'PYTHONSAFEPATH': '1'})):
            with self.subTest(flags=flags, env=env):
                doc['run'].update(command=['python', *flags, '-m', 'make_data', '{output}'],
                                  sources=[], env={'PYTHONPATH': 'src', **env})
                dataset.write_text(json.dumps(doc))
                self.commit_fixture('Use the module selected by safe path')
                self.assert_unsharable('datasets/numbers.*src/make_data.py.*export-ignore')

    def test_python_module_flags_require_the_delivered_local_module(self):
        dataset = self.numbers_fixture()
        code = self.repo / 'code'
        (code / 'src').mkdir()
        for filename in ('make_data.py', 'common.py'):
            shutil.copyfile(code / filename, code / 'src' / filename)
        (self.repo / '.gitattributes').write_text('code/src/make_data.py export-ignore\n')
        doc = json.loads(dataset.read_text())
        doc['run']['sources'] = ['src']
        args = doc['run']['command'][2:]
        for flags in (['-m', 'src.make_data'], ['-Bmsrc.make_data'], ['-X', 'dev', '-Bm', 'src.make_data']):
            with self.subTest(flags=flags):
                doc['run']['command'] = ['python', *flags, *args]
                dataset.write_text(json.dumps(doc))
                self.commit_fixture('Select a local module')
                self.assert_unsharable('datasets/numbers.*src/make_data.py.*export-ignore')

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_directory_needs_contents_and_entry_point(self):
        self.exercise_directory(False)

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_linked_directory_needs_contents_and_entry_point(self):
        self.exercise_directory(True)

    def test_history_respects_individual_rebuild_labels(self):
        dataset = self.numbers_fixture()
        doc = json.loads(dataset.read_text())
        (self.repo / 'code/make_data.py').unlink()
        doc['earlier_work'] = {'rebuild': 'after-inputs'}
        dataset.write_text(json.dumps(doc))
        self.commit_fixture('Requires earlier weights')
        self.assert_unsharable('datasets/numbers.*make_data.py.*[Cc]ommit')
        for label in ('no', 'needs-work'):
            doc['earlier_work'] = {'rebuild': label, 'reason': 'The recorded script is unavailable here.'}
            dataset.write_text(json.dumps(doc))
            self.commit_fixture('Document unavailable sources for ' + label)
            for current in (True, False):
                _, warnings = desktop_git.sharing_review(self.repo / 'project', current_only=current)
                self.assertIn('historical dependencies', ' '.join(warnings))

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_required_script_must_survive_git_archive_in_both_exports(self):
        self.numbers_fixture()
        manifest = self.repo / 'project/tuldok.json'
        doc = json.loads(manifest.read_text())
        attributes = self.repo / '.gitattributes'
        attributes.write_text('code/make_data.py export-ignore\n')
        self.commit_fixture('Exclude a script named in run.sources')
        # A local override lets the author build but is absent from the recipient's clone.
        override = self.repo / '.git/info/attributes'
        override.write_text('code/make_data.py -export-ignore\n')
        problem = 'make_data.py.*export-ignore'
        self.assert_unsharable(problem)
        override.unlink()
        doc['code_paths'] = sorted(p.name for p in (self.repo / 'code').iterdir())
        manifest.write_text(json.dumps(doc))
        self.commit_fixture('Select the excluded script explicitly')
        self.assert_unsharable(problem)
        with self.assertRaisesRegex(snapshot.SnapshotError, problem):
            snapshot.prepare(self.repo / 'code', doc['code_paths'], home=self.root / 'omitted')
        attributes.unlink()
        self.commit_fixture('Include the script in the build snapshot')
        self.build_numbers('repaired')

    def commit_fixture(self, message):
        subprocess.run(['git', 'add', '-A'], cwd=self.repo, check=True)
        subprocess.run(['git', 'commit', '-qm', message], cwd=self.repo, check=True)

    def assert_unsharable(self, problem):
        project = self.repo / 'project'
        self.assertTrue(check.check_folder(project).ok)
        for mode in ('snapshot', 'history'):
            current = mode == 'snapshot'
            dest = self.root / f'{mode}-{snapshot.head(project)}.bundle'
            with self.subTest(mode=mode, operation='review'):
                with self.assertRaisesRegex(ValueError, problem):
                    desktop_git.sharing_review(project, current_only=current)
            with self.subTest(mode=mode, operation='bundle'):
                with self.assertRaisesRegex(ValueError, problem):
                    desktop_git.bundle(project, dest, current_only=current)
                self.assertFalse(dest.exists())

    def build_recipients(self, control, script, target, output, expected):
        project = self.repo / 'project'
        for mode in ('snapshot', 'history'):
            with self.subTest(control=control, mode=mode):
                current = mode == 'snapshot'
                root = self.root / f'{control}-{mode}'
                root.mkdir()
                bundle = root / 'project.bundle'
                revision, warnings = desktop_git.sharing_review(project, current_only=current)
                self.assertEqual(warnings, [])
                desktop_git.bundle(project, bundle, current_only=current, reviewed_revision=revision)
                peer = root / 'peer'
                subprocess.run(['git', 'clone', '-q', bundle, peer], check=True, timeout=15)
                folder = peer / 'project'
                report = check.check_folder(folder)
                self.assertTrue(report.ok, report.problems)
                self.assertFalse((peer / 'private').exists())
                doc = report.project
                with mock.patch.dict(os.environ, {local.HOME_VARIABLE: str(root / 'products')}):
                    try:
                        with store.open_project(folder) as opened:
                            self.assertEqual(builds.runs(opened), [])
                            self.assertTrue(environments.connect(opened, 'environments/test-python', sys.executable)['ok'])
                            made = plan.build_plan(opened, [target])
                        self.assertEqual(made['counts']['build'], 1)
                        prepared = snapshot.prepare(folder / doc['code_root'], doc.get('code_paths'), home=local.home(doc['id']))
                        self.assertTrue((Path(prepared.code_root) / script).is_file())
                        done = builds.execute(folder, made, confirm=lambda _: True)
                        self.assertTrue(done['ok'], done)
                        with store.open_project(folder) as opened:
                            product, = builds.products(opened, target)
                            self.assertEqual(plan.build_plan(opened, [target])['counts']['build'], 0)
                        self.assertEqual(json.loads((Path(product['directory']) / output).read_text()), expected)
                    finally:
                        store.drop_project(doc['id'])

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_code_root_link_must_survive_both_exports(self):
        project = desktop.create_project(self.repo, 'Linked code')
        manifest = project / 'tuldok.json'
        doc = dict(json.loads(manifest.read_text()), code_root='../code-link', code_paths=['run.py'])
        manifest.write_text(json.dumps(doc))
        (self.repo / 'src').mkdir()
        (self.repo / 'src/run.py').write_text(
            "import sys\nfrom pathlib import Path\n(Path(sys.argv[1]) / 'value.json').write_text('42')\n")
        (self.repo / 'code-link').symlink_to('src')
        (self.repo / 'private').write_text('for the author only')
        ignore = self.repo / '.gitignore'
        ignore.write_text('/code-link\n/private\n')
        shutil.copytree(BUILDABLE / 'project/environments', project / 'environments')
        (project / 'datasets').mkdir()
        (project / 'datasets/value.json').write_text(json.dumps({
            'format': 'tuldok_definition_v1', 'kind': 'dataset', 'title': 'A value',
            'run': {'command': ['python', 'run.py', '{output}'], 'sources': ['run.py'],
                    'environment': 'environments/test-python',
                    'outputs': {'data': {'path': 'value.json', 'role': 'data'}}}
        }))
        self.commit_fixture('Ignore the path to the code')
        self.assert_unsharable('code_root.*code-link.*[Cc]ommit')
        ignore.write_text('/private\n')
        self.commit_fixture('Track the relative link')
        self.build_recipients('linked', 'run.py', 'datasets/value', 'value.json', 42)
        manifest.write_text(json.dumps(dict(doc, code_root='../src')))
        self.commit_fixture('Use the direct path')
        self.build_recipients('direct', 'run.py', 'datasets/value', 'value.json', 42)

    def test_ignored_research_decisions_cannot_disappear_silently(self):
        project = desktop.create_project(self.repo, 'Study')
        (self.repo / '.gitignore').write_text('project/notes/\n')
        subprocess.run(['git', 'add', '.gitignore'], cwd=self.repo, check=True)
        subprocess.run(['git', 'commit', '-qm', 'Ignore notes'], cwd=self.repo, check=True)
        desktop_git.commit_project(project, desktop_git.project_changes(project), 'Study')
        (project / 'notes').mkdir()
        (project / 'notes/review.md').write_text('An important constraint')
        with self.assertRaisesRegex(ValueError, 'notes/review.md'):
            desktop_git.sharing_review(project)

    def test_snapshot_export_contains_only_the_current_tree_even_from_a_shallow_clone(self):
        project = desktop.create_project(self.repo, 'Study')
        old = project / 'README.md'
        old.write_text('Old measurements')
        desktop_git.commit_project(project, desktop_git.project_changes(project), 'Draft')
        old_blob = subprocess.check_output(['git', 'hash-object', str(old)]).strip()
        old.unlink()
        head = desktop_git.commit_project(project, desktop_git.project_changes(project), 'Remove generated data')
        shallow, peer = self.root / 'shallow', self.root / 'peer'
        subprocess.run(['git', 'clone', '-q', '--depth=1', self.repo.as_uri(), shallow], check=True, timeout=15)
        for source in (self.repo, shallow):
            archive = self.root / (source.name + '.bundle')
            desktop_git.bundle(source / 'project', archive, current_only=True)
            target = peer / source.name
            subprocess.run(['git', 'clone', '-q', archive, target], check=True, timeout=15)
            self.assertEqual(snapshot.head(source), head)
            def tree(path):
                return subprocess.check_output(['git', '-C', path, 'rev-parse', 'HEAD^{tree}'])
            self.assertEqual(tree(source), tree(target))
            self.assertEqual(subprocess.check_output(['git', '-C', target, 'rev-list', '--count', 'HEAD']), b'1\n')
            self.assertNotEqual(subprocess.run(['git', '-C', target, 'cat-file', '-e', old_blob]).returncode, 0)

    def test_only_reviewed_files_enter_the_commit_and_the_bundle_can_be_cloned(self):
        project = desktop.create_project(self.repo, 'Intent recognition')
        initial = desktop_git.project_changes(project)
        self.assertEqual([path for path, _ in initial], ['tuldok.json'])
        revision = desktop_git.commit_project(project, initial, 'First study')
        note = project / 'notes' / 'result.md'
        note.parent.mkdir()
        note.write_text('Draft')
        reviewed = desktop_git.project_changes(project)
        note.write_text('Final result')
        with self.assertRaises(ValueError):
            desktop_git.commit_project(project, reviewed, 'Stale')
        bundle = self.root / 'export.bundle'
        with self.assertRaises(ValueError):
            desktop_git.bundle(project, bundle)
        last = desktop_git.commit_project(project, desktop_git.project_changes(project), 'Record the result')
        self.assertNotEqual(revision, last)
        with self.assertRaises(ValueError):
            desktop_git.bundle(project, self.repo / 'nested.bundle')
        desktop_git.bundle(project, bundle)
        with self.assertRaises(FileExistsError):
            desktop_git.bundle(project, bundle)
        peer = self.root / 'peer'
        subprocess.run(['git', 'clone', '-q', str(bundle), str(peer)], capture_output=True, check=True, timeout=15)
        self.assertEqual(snapshot.head(peer), last)
        self.assertEqual(subprocess.check_output(['git', '-C', str(peer), 'branch', '--show-current']).strip(), b'main')
        self.assertEqual(bundle.stat().st_mode & 0o077, 0)
        self.assertEqual((peer / 'project/notes/result.md').read_text(), 'Final result')
        self.assertEqual(desktop.validate(peer / 'project')['name'], 'Intent recognition')
        note.unlink()
        desktop_git.commit_project(project, desktop_git.project_changes(project), 'Remove the note')
        self.assertEqual(desktop_git.project_changes(project), [])

    def test_creation_preserves_nonempty_directories_and_rejects_unreviewed_files(self):
        project = desktop.create_project(self.repo, 'One')
        with self.assertRaises(ValueError):
            desktop.create_project(self.repo, 'Two')
        self.assertEqual(desktop.validate(project)['name'], 'One')
        (project / 'weights.bin').write_bytes(b'local')
        with self.assertRaises(ValueError):
            desktop_git.project_changes(project)

    def test_desktop_library_rejects_other_files_and_links(self):
        path = self.root/'saved.json'
        self.assertEqual(desktop._library_snapshot(path), (b'', 0))
        for raw in [b'<html>', b'{}', b'x' * (8 * 1024 * 1024 + 1)]:
            path.write_bytes(raw)
            self.assertEqual(desktop._library_snapshot(path), (b'', 0))
        path.write_text(json.dumps(dict(format='tuldok_research_map_v1', studies=[
            dict(id='jepa', title='JEPA', links={}, models=[])])))
        link = self.root/'link.json'
        link.symlink_to(path)
        self.assertEqual(desktop._library_snapshot(path)[1], 1)
        self.assertEqual(desktop._library_snapshot(link), (b'', 0))

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Needs a disposable PostgreSQL cluster.')
    def test_desktop_library_uses_only_the_signed_in_owners_snapshot(self):
        project = desktop.create_project(self.repo, 'Pilots')
        path = self.root/'library.json'
        model = dict(id='recipes/base', title='Base', links={}, seed=17, source='/private/model.json')
        entry = dict(id='jepa', title='JEPA', links={}, models=[model], report='/private/report.html')
        path.write_text(json.dumps(dict(format='tuldok_research_map_v1', studies=[entry])))
        workspace = desktop.Workspace(project, research_library=path)
        self.addCleanup(store.drop_project, workspace.document['id'])
        self.addCleanup(workspace.close)
        self.assertEqual(workspace.start_page, workspace.url + '?library=1#map')
        path.write_text('changed after opening')
        url = workspace.url + 'api/desktop/research-library'

        def refused(request, status):
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request, timeout=5)
            self.assertEqual(error.exception.code, status)

        refused(url, 401)
        request = urllib.request.Request(workspace.url + 'api/access/session',
                                         json.dumps({'token': workspace.login_code()}).encode(),
                                         {'Origin': workspace.url.rstrip('/'), 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=5) as response:
            cookie = response.headers['Set-Cookie'].split(';')[0]
        headers = {'Cookie': cookie}
        refused(urllib.request.Request(url, headers={'Authorization': 'Bearer ' + cookie.split('=', 1)[1]}), 403)
        refused(urllib.request.Request(url, headers=dict(headers, Origin='http://example.invalid')), 403)
        refused(urllib.request.Request(url + '?file=other.json', headers=headers), 409)
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=5) as response:
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            payload = response.read()
            self.assertNotIn(b'/private', payload)
            model.pop('source')
            entry.pop('report')
            self.assertEqual(json.loads(payload)['studies'], [entry])

    def test_profile_accepts_a_research_map_only_for_desktop(self):
        from scripts import research_profile

        page = 'Research collection #1.html'
        with mock.patch.dict(sys.modules, tkinter=mock.Mock()), mock.patch.object(desktop, 'main') as show:
            self.assertEqual(research_profile.control(self.root, ['desktop', '--research-map', page]), 0)
            show.assert_called_once_with(research_map=Path(page), research_library=None)
            show.reset_mock()
            self.assertEqual(research_profile.control(self.root, ['desktop', '--research-library', 'saved.json']), 0)
            show.assert_called_once_with(research_map=None, research_library=Path('saved.json'))
        with mock.patch.object(research_profile, 'service') as service, mock.patch('sys.stderr'):
            with self.assertRaises(SystemExit) as error:
                research_profile.control(self.root, ['stop', '--research-map', page])
            self.assertEqual(error.exception.code, 2)
            service.assert_not_called()

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL') and os.environ.get('TULDOK_TEST_DESKTOP'),
                         'Run with TULDOK_TEST_DESKTOP=1 under Xvfb against a disposable database.')
    def test_picker_chooses_library_before_open_and_locks_active_snapshot(self):
        import tkinter
        window = tkinter.Tk()
        self.addCleanup(gc.collect)
        self.addCleanup(window.destroy)
        picker = desktop.Picker(window)
        picker.dialog = mock.Mock()
        picker.files = mock.Mock()
        self.addCleanup(picker.close)
        project = desktop.create_project(self.repo, 'Study')
        manifest = str(project / 'tuldok.json')
        library = self.root / 'Research comparisons.map.json'
        library.write_text(json.dumps(dict(format='tuldok_research_map_v1', studies=[
            dict(id='jepa', title='JEPA', links={}, models=[])])))
        empty = self.root / 'empty.json'
        empty.write_text(json.dumps(dict(format='tuldok_research_map_v1', studies=[])))
        link = self.root / 'link.json'
        link.symlink_to(library)
        picker.files.askopenfilename.side_effect = [str(library), '', str(empty), str(link), manifest,
                                                   manifest, manifest]

        def press(name):
            picker.buttons[name].invoke()

        self.assertTrue(picker.buttons['detach'].instate(['disabled']))
        for errors in (0, 0, 1, 2):
            press('library')
            self.assertIn(str(library), picker.library.get())
            self.assertEqual(picker.dialog.showerror.call_count, errors)
        press('open')
        self.assertIn('1 study', picker.library.get())
        self.assertTrue(picker.workspace.start_page.endswith('?library=1#map'))
        library.unlink()
        for name in ('library', 'detach'):
            self.assertTrue(picker.buttons[name].instate(['disabled']))
        picker.refresh()
        self.assertIn('1 study', picker.library.get())
        press('close')
        press('open')
        self.assertIn('unavailable', picker.library.get())
        self.assertIsNotNone(picker.workspace)
        press('close')
        press('detach')
        self.assertIsNone(picker.research_library)
        self.assertNotIn(str(library), picker.library.get())
        press('open')
        self.assertTrue(picker.workspace.start_page.endswith('#overview'))
        self.assertEqual(picker.dialog.showerror.call_count, 2)

    @unittest.skipUnless(os.environ.get('TULDOK_TEST_DESKTOP'), 'Run with TULDOK_TEST_DESKTOP=1 under Xvfb.')
    def test_saved_map_is_explicit_and_independent_of_the_workspace(self):
        import tkinter
        window = tkinter.Tk()
        self.addCleanup(window.destroy)
        invalid = self.root / 'other.json'
        invalid.write_text('{}')
        page = self.root / 'Équipe #1 ? 50%.html'
        page.write_text('<title>Research map</title>')
        with mock.patch('webbrowser.open_new_tab', return_value=True) as show:
            picker = desktop.Picker(window, research_map=page)
            picker.dialog = mock.Mock()
            show.assert_not_called()
            picker.buttons['map'].invoke()
            show.assert_called_once_with(page.as_uri())
            self.assertIsNone(picker.workspace)
            self.assertEqual(picker.code.get(), '')
            show.return_value = False
            picker.buttons['map'].invoke()
            self.assertIn(str(page), picker.status.get())
            page.unlink()
            picker.buttons['map'].invoke()
            other = self.root / 'other.html'
            other.write_text('<title>Another file</title>')
            page.symlink_to(other)
            picker.buttons['map'].invoke()
            picker.research_map = invalid
            picker.buttons['map'].invoke()
            self.assertEqual(show.call_count, 2)
            self.assertEqual(picker.dialog.showerror.call_count, 3)

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL') and os.environ.get('TULDOK_TEST_DESKTOP'),
                         'Run with TULDOK_TEST_DESKTOP=1 under Xvfb against a disposable database.')
    def test_picker_and_browser_session(self):
        import tkinter
        window = tkinter.Tk()
        def release_tk(reference):
            # Collect callback cycles here. A later HTTP worker can trigger Python GC,
            # but Tcl must always release its interpreter on the creating thread.
            gc.collect()
            self.assertIsNone(reference(), 'The picker retained its Tk interpreter')

        self.addCleanup(release_tk, weakref.ref(window))
        self.addCleanup(window.destroy)
        picker = desktop.Picker(window)
        self.assertNotIn('map', picker.buttons)
        picker.files = mock.Mock()
        picker.questions = mock.Mock()
        picker.dialog = mock.Mock()
        picker.files.askdirectory.return_value = str(self.repo)
        picker.questions.askstring.return_value = 'A new study'
        picker.buttons['new'].invoke()
        window.update()
        picker.dialog.showerror.assert_not_called()
        self.assertEqual(picker.title.get(), 'A new study')
        workspace = picker.workspace
        self.addCleanup(store.drop_project, workspace.document['id'])
        self.addCleanup(lambda: picker.close() if picker.workspace else None)
        self.assertEqual(picker.code.get(), '')
        with mock.patch('webbrowser.open', return_value=True) as launch:
            picker.buttons['browser'].invoke()
            launch.assert_called_once_with(workspace.url + '#overview')
        picker.buttons['login'].invoke()
        code = picker.code.get()
        self.assertTrue(code)
        request = urllib.request.Request(workspace.url + 'api/access/session',
                                         json.dumps({'token': code}).encode(),
                                         {'Origin': workspace.url.rstrip('/'), 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertEqual(json.load(response)['kind'], 'owner')
        with self.assertRaises(urllib.error.HTTPError) as replay:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(replay.exception.code, 401)
        picker.questions.askstring.return_value = 'My first revision'
        picker.buttons['commit'].invoke()
        picker.files.asksaveasfilename.return_value = str(self.root / 'share.bundle')
        def choose(cancel=False):
            if not window.grab_current():
                window.after(50, choose, cancel)
                return
            if cancel:
                window.grab_current().focus_force()
                window.grab_current().event_generate('<Escape>')
                return

            def visit(widget):
                for child in widget.winfo_children():
                    if child.winfo_class() == 'TButton' and child['text'] == 'Choose destination…':
                        child.invoke()
                        return True
                    if visit(child):
                        return True
                return False
            self.assertTrue(visit(window))

        window.after(50, choose, True)
        picker.buttons['export'].invoke()
        picker.files.asksaveasfilename.assert_not_called()
        window.after(200, choose)
        picker.buttons['export'].invoke()
        picker.dialog.showerror.assert_not_called()
        self.assertTrue((self.root / 'share.bundle').is_file())
        picker.files.asksaveasfilename.return_value = str(self.root / 'snapshot.bundle')
        window.after(200, choose)
        picker.buttons['snapshot'].invoke()
        picker.dialog.showerror.assert_not_called()
        self.assertTrue((self.root / 'snapshot.bundle').is_file())
        picker.buttons['close'].invoke()
        self.assertEqual(picker.code.get(), '')
        picker.files.askopenfilename.return_value = str(workspace.directory / 'tuldok.json')
        picker.buttons['open'].invoke()
        picker.dialog.showerror.assert_not_called()
        self.assertEqual(picker.workspace.document, workspace.document)
        self.assertFalse(workspace.thread.is_alive())
