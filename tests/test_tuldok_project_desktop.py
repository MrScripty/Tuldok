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
from unittest import mock
import urllib.error
import urllib.request
import weakref

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tuldok_project import desktop, desktop_git, local, snapshot, store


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
        summary.write_text(original.replace(original.splitlines()[1].split(',')[-2], source_revision))
        revision = commit('Cite the source in this history')
        self.assertEqual(desktop_git.sharing_review(project), (revision, []))
        self.assertIn('snapshot omits', desktop_git.sharing_review(project, current_only=True)[1][0])
        (self.repo / '.gitignore').write_text('training/\n')
        subprocess.run(['git', 'rm', '-qr', '--cached', 'training'], cwd=self.repo, check=True)
        commit('The data is ignored')
        self.assertIn('training, absent', desktop_git.sharing_review(project)[1][0])
        with self.assertRaisesRegex(ValueError, 'revision changed'):
            desktop_git.bundle(project, self.root / 'out.bundle', reviewed_revision=revision)
        self.assertFalse((self.root / 'out.bundle').exists())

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
        picker.buttons['export'].invoke()
        picker.dialog.showerror.assert_not_called()
        self.assertTrue((self.root / 'share.bundle').is_file())
        picker.files.asksaveasfilename.return_value = str(self.root / 'snapshot.bundle')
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
