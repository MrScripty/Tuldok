"""The code a run sees: snapshots of one commit, scratch runs, and what changed since a commit.

Each test builds a small Git repository in a temporary directory whose path
contains a space, with user.name and user.email set in that repository only,
and points TULDOK_PROJECT_HOME at a temporary directory so nothing is written
under the owner's home. Snapshots are read-only; the clean-up makes them
writable again before the temporary directory is removed.
"""
import hashlib
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tuldok_project import local, snapshot  # noqa: E402
from tuldok_project.snapshot import SnapshotError  # noqa: E402

PROJECT_ID = '0123456789abcdef0123456789abcdef'


class Repository(unittest.TestCase):
    """A fresh repository with a committed tree under 'Linux Software/repo', and an empty local home."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(self._make_writable, Path(directory.name))
        self.base = Path(directory.name) / 'Linux Software'
        patcher = mock.patch.dict(os.environ, {local.HOME_VARIABLE: str(self.base / 'tuldok home')})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.home = Path(local.home(PROJECT_ID))
        self.repo = self.base / 'repo'
        self.repo.mkdir(parents=True)
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'commit.gpgsign', 'false')
        self.write('README.md', 'top\n')
        self.write('lab/train.py', 'print("train")\n')
        self.write('lab/run.sh', '#!/bin/sh\necho run\n', executable=True)
        self.write('lab/data dir/table one.csv', 'a,b\n1,2\n')
        self.write('configs/k1.json', '{}\n')
        self.write('other/notes.txt', 'unrelated\n')
        os.symlink('train.py', self.repo / 'lab' / 'link.py')
        self.commit('first')

    @staticmethod
    def _make_writable(root):
        for current, directories, files in os.walk(root):
            for name in directories:
                path = os.path.join(current, name)
                if not os.path.islink(path):
                    os.chmod(path, 0o755)
        if root.exists():
            os.chmod(root, 0o755)

    def test_exact_project_documents_check_object_identity_during_discovery(self):
        commit = self.git('rev-parse', 'HEAD')
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            docs = snapshot.ProjectDocuments(self.repo/'lab', commit=commit, exact=True)
        self.assertEqual(git.call_count, 1)
        self.assertEqual((docs.top, docs.prefix, docs.commit), (str(self.repo), 'lab', commit))
        self.git('tag', '-a', 'test', '-m', 'indirect')
        for bad in [self.git('rev-parse', 'test'), self.git('rev-parse', 'HEAD^{tree}'),
                    commit[:12], '0'*40, commit+'\n']:
            with self.subTest(bad=bad), self.assertRaises(SnapshotError):
                snapshot.ProjectDocuments(self.repo/'lab', commit=bad, exact=True)

    def test_following_documents_require_regular_files_and_matching_limits(self):
        docs = snapshot.ProjectDocuments(self.repo/'lab')
        hints = {'train.py': 50, 'run.sh': 50}
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            self.assertEqual(list(docs.required({}, {'README.md': 10}, following=hints)), [b'top\n'])
            self.assertEqual(list(docs.required({'run.sh': 50, 'train.py': 50}, {})),
                             [b'#!/bin/sh\necho run\n', b'print("train")\n'])
        self.assertEqual([c.args[2] for c in git.call_args_list], ['ls-tree', 'cat-file'])
        for path in ('missing', 'link.py'):
            self.assertEqual(list(docs.required({'run.sh': 50}, {}, following={path: 50})), [b'#!/bin/sh\necho run\n'])
            self.assertIsNone(docs.required({path: 50}, {}))
            with self.assertRaisesRegex(SnapshotError, f'Restore lab/{path} as a regular file at {docs.commit}'):
                docs.required({'run.sh': 50, path: 50}, {}, report_missing=True)
            self.assertEqual(list(docs.required({'run.sh': 50}, {}, following={path: 50}, report_missing=True)),
                             [b'#!/bin/sh\necho run\n'])
        list(docs.required({'run.sh': 50}, {}, following={'train.py': 50}))
        with self.assertRaisesRegex(SnapshotError, 'at most 3'):
            docs.required({'train.py': 3}, {})

    def test_large_following_documents_wait_for_a_separate_request(self):
        self.write('lab/large', 'a'*(1 << 20))
        self.commit('large file')
        docs = snapshot.ProjectDocuments(self.repo/'lab')
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            self.assertEqual(list(docs.required({'run.sh': 50}, {}, following={'large': 1 << 20})),
                             [b'#!/bin/sh\necho run\n'])
        self.assertEqual(git.call_args.args[3], 'blob')
        self.assertEqual(len(next(docs.required({'large': 1 << 20}, {}))), 1 << 20)

    def test_partial_clone_reads_do_not_fetch_missing_blobs(self):
        self.git('config', 'uploadpack.allowFilter', 'true')
        clone = self.base / 'partial'
        self.git('clone', '-q', '--filter=blob:none', '--no-checkout', self.repo.as_uri(), str(clone))
        head = self.git('rev-parse', 'HEAD', cwd=clone)
        # This remote is reachable. Reading the missing blob would succeed if Git fetched it.
        with self.assertRaises(SnapshotError):
            snapshot.file_at(clone, head, 'README.md', 1024, regular_only=True)
        self.git('checkout', '-q', cwd=clone)
        _blob, text = snapshot.file_at(clone, head, 'README.md', 1024, regular_only=True)
        self.assertEqual(text, b'top\n')

    def git(self, *arguments, cwd=None, date=None):
        environment = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
        environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
        if date is not None:
            environment.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        done = subprocess.run(['git', '-C', str(cwd or self.repo), *arguments], capture_output=True, text=True,
                              env=environment, check=True)
        return done.stdout.strip()

    def write(self, relative, text, *, executable=False):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        if executable:
            path.chmod(0o755)

    def commit(self, message):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', message)
        return self.git('rev-parse', 'HEAD')

    def head(self):
        return self.git('rev-parse', 'HEAD')

    def prepare(self, code_root=None, code_paths=None, **options):
        return snapshot.prepare(code_root or self.repo, code_paths, home=self.home, **options)


class CommittedFiles(Repository):
    def test_required_batches_unique_contents_in_request_order(self):
        payload = b'\0binary\n\n'
        (self.repo / 'lab/binary').write_bytes(payload)
        self.write('lab/copy', 'top\n')
        self.write('lab/empty', '')
        self.commit('duplicate, binary and empty')
        docs = snapshot.ProjectDocuments(self.repo / 'lab')
        local = {'binary': 50, 'copy': 4, 'empty': 0, 'train.py': None}
        root = {'README.md': 4, 'configs/k1.json': 3}
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            for _ in range(2):
                self.assertEqual(list(docs.required(local, root)), [payload, b'top\n', b'', None, b'top\n', b'{}\n'])
            reads = [c for c in git.call_args_list if 'cat-file' in c.args]
            self.assertEqual(len(reads), 2)
            for call in reads:
                self.assertIn('--batch', call.args)
                self.assertEqual(len(call.kwargs['input_data'].splitlines()), 4)

    def test_required_checks_all_paths_before_reading_any_body(self):
        docs = snapshot.ProjectDocuments(self.repo / 'lab')
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            for path in ('link.py', 'missing'):
                self.assertIsNone(docs.required({'train.py': 50, path: 50}, {}))
            with self.assertRaisesRegex(SnapshotError, 'at most 3'):
                docs.required({'train.py': 50}, {'README.md': 3})
            self.assertEqual(list(docs.required({'train.py': None}, {})), [None])
            self.assertFalse(any('cat-file' in c.args for c in git.call_args_list))

    def test_regular_requests_preserve_repeats_and_refuse_an_incomplete_group(self):
        docs = snapshot.ProjectDocuments(self.repo / 'lab')
        paths = ['README.md', 'configs/k1.json', 'README.md']
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            self.assertEqual(list(docs.required_regular(iter(paths), 4)), [b'top\n', b'{}\n', b'top\n'])
            reads = [c for c in git.call_args_list if 'cat-file' in c.args]
            self.assertEqual(len(reads), 1)
            self.assertEqual(len(reads[0].kwargs['input_data'].splitlines()), 2)
            git.reset_mock()
            for invalid in ('../README.md', 'configs', 'missing.json'):
                with self.assertRaises(SnapshotError):
                    list(docs.required_regular([*paths, invalid], 4))
            self.assertFalse(any('cat-file' in c.args for c in git.call_args_list))

    def test_required_bounds_prefetch_by_count_and_bytes(self):
        paths = {f'n{i}': 10 for i in range(65)}
        for path in paths:
            self.write(path, path)
        self.write('big', 'x' * (1 << 20))
        self.commit('more than one batch')
        docs = snapshot.ProjectDocuments(self.repo)
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            data = docs.required(paths, {})
            self.assertEqual(next(data), b'n0')
            reads = [c for c in git.call_args_list if 'cat-file' in c.args]
            self.assertEqual(len(reads), 1)
            self.assertEqual(len(reads[0].kwargs['input_data'].splitlines()), 64)
            self.assertEqual(list(data), [p.encode() for p in list(paths)[1:]])
            git.reset_mock()
            data = docs.required({'README.md': 4, 'big': 1 << 20}, {})
            self.assertEqual(next(data), b'top\n')
            reads = [c for c in git.call_args_list if 'cat-file' in c.args]
            self.assertEqual(len(reads), 1)
            self.assertIn('blob', reads[0].args)
            self.assertEqual(next(data), b'x' * (1 << 20))

    def test_required_rejects_damaged_batch_before_first_result(self):
        docs = snapshot.ProjectDocuments(self.repo)
        for damage in (lambda b: b[:-1], lambda b: b + b'\n', lambda b: b[:-1] + b'x',
                       lambda b: b.replace(b'{}\n', b'[]\n')):
            data = docs.required({'README.md': 4, 'configs/k1.json': 3}, {})
            git = snapshot._git
            with mock.patch.object(snapshot, '_git', side_effect=lambda *a, **kw: damage(git(*a, **kw))):
                with self.assertRaises(SnapshotError):
                    next(data)

    def test_regular_blob_lookup_excludes_git_symlinks(self):
        root = self.repo / 'lab'
        (root / 'receipt.json').symlink_to('train.py')
        self.git('add', 'lab/receipt.json')
        self.git('commit', '-qm', 'Commit link')
        self.assertEqual(snapshot.file_at(root, self.head(), 'receipt.json', 100)[1], b'train.py')
        self.assertIsNone(snapshot.file_at(root, self.head(), 'receipt.json', 100, regular_only=True))

    def test_order_limits_literal_names_and_missing_paths(self):
        root = self.repo / 'lab'
        commit = self.head()
        limits = {'train.py': 100, 'data dir/table one.csv': 20, '*.py': 30, 'data dir': 40, 'run.sh': None}
        expected = [snapshot.file_at(root, commit, path, limit) for path, limit in limits.items()]
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            actual = list(snapshot.files_at(root, commit, limits))
            self.assertEqual(sum(call.args[2] == 'ls-tree' for call in git.call_args_list), 1)
        self.assertEqual(actual, expected)
        self.assertEqual(actual[1][1], b'a,b\n1,2\n')
        self.assertEqual(actual[2:4], [None, None])
        self.assertIsNone(actual[4][1])
        with self.assertRaisesRegex(SnapshotError, 'at most 1'):
            list(snapshot.files_at(root, commit, {'run.sh': None, 'train.py': 1}))
        original = snapshot._git

        def corrupt(*args):
            return b'bad' if args[2] == 'cat-file' else original(*args)

        with mock.patch.object(snapshot, '_git', side_effect=corrupt):
            with self.assertRaisesRegex(SnapshotError, 'identifier'):
                list(snapshot.files_at(root, commit, {'train.py': 100}))


class Prepare(Repository):
    def test_completed_command_reuses_only_its_own_intact_archive(self):
        original = self.prepare()

        def inspect(paths=None):
            return snapshot.proposed(self.repo, paths, self.home, inspection=True, executed=original)

        self.write('other/notes.txt', 'change')
        with mock.patch.object(snapshot, '_intact', wraps=snapshot._intact) as verify:
            self.assertIs(inspect()[0], original)
            self.assertEqual(verify.call_count, 1)
        with self.assertRaisesRegex(SnapshotError, 'selection changed'):
            inspect(['lab'])
        self.commit('Independent edit')
        self.assertNotEqual(inspect()[0].commit, original.commit)
        source = Path(original.directory) / 'lab/train.py'
        source.chmod(0o644)
        source.write_text('damaged')
        with self.assertRaisesRegex(SnapshotError, 'cached code changed'):
            inspect()
        self.assertEqual(source.read_text(), 'damaged')

    def test_inspections_retain_one_tree_and_leave_execution_snapshots_alone(self):
        durable = self.prepare()
        def inspect(paths=None):
            return snapshot.proposed(self.repo, paths, self.home, inspection=True)[0]

        self.assertEqual(inspect().directory, durable.directory)
        self.write('other/notes.txt', 'change')
        self.commit('new unrelated revision')
        with mock.patch.object(snapshot, 'extract_code', wraps=snapshot.extract_code) as extract:
            first = inspect()
            self.assertEqual(first.directory, inspect().directory)
            self.assertEqual(extract.call_count, 1)
        self.assertNotEqual(Path(first.directory).parent, Path(durable.directory).parent)
        source = Path(first.directory) / 'lab/train.py'
        source.chmod(0o644)
        source.write_text('damaged')
        inspect()
        self.assertEqual(source.read_bytes(), (self.repo / 'lab/train.py').read_bytes())
        with mock.patch.object(snapshot, 'extract_code', side_effect=OSError):
            with self.assertRaises(SnapshotError):
                inspect(['lab'])
        self.assertTrue(source.exists())
        subset = inspect(['lab'])
        self.assertFalse(source.exists())
        self.assertFalse((Path(subset.directory) / 'README.md').exists())
        serving, _ = snapshot.proposed(self.repo, None, self.home)
        self.write('other/notes.txt', 'later')
        self.commit('another unrelated revision')
        newest = inspect()
        self.assertFalse(Path(subset.directory).exists())
        self.assertTrue(Path(newest.directory).exists())
        for old in (durable, serving):
            snapshot.verify_cache(old, self.home)
        self.assertEqual(len(list((self.home / 'code').iterdir())), 2)

    def test_claimed_preview_is_verified_before_execution_and_repaired_after_interruption(self):
        for i in range(2):
            self.write('other/notes.txt', str(i))
            self.commit('Revision for preview')
            preview = self.prepare(inspection=True)
            source = Path(preview.directory) / 'lab/train.py'
            if not i:
                source.chmod(0o644)
                source.write_text('damaged')
            else:
                with mock.patch.object(snapshot.os, 'replace', side_effect=OSError):
                    with self.assertRaises(SnapshotError):
                        snapshot.reserve(self.repo, None, home=self.home)()
            execution = snapshot.reserve(self.repo, None, home=self.home)()
            self.assertEqual((Path(execution.directory) / 'lab/train.py').read_bytes(),
                             (self.repo / 'lab/train.py').read_bytes())
            snapshot.verify_cache(execution, self.home)

    def test_inspection_refuses_linked_cache(self):
        self.home.mkdir(parents=True, exist_ok=True)
        outside = self.base / 'other folder'
        outside.mkdir()
        (self.home / 'code-previews').symlink_to(outside)
        with self.assertRaises(SnapshotError):
            snapshot.prepare(self.repo, home=self.home, inspection=True)
        self.assertEqual(list(outside.iterdir()), [])

    def test_clean_repository_makes_a_snapshot_of_the_commit(self):
        made = self.prepare()
        commit = self.head()
        self.assertEqual(made.commit, commit)
        self.assertFalse(made.scratch)
        self.assertEqual(made.directory, str(self.home / 'code' / commit))
        self.assertEqual(made.code_root, made.directory)
        self.assertEqual(made.prefix, '')
        root = Path(made.code_root)
        self.assertEqual((root / 'lab' / 'train.py').read_text(), 'print("train")\n')
        self.assertEqual((root / 'lab' / 'data dir' / 'table one.csv').read_text(), 'a,b\n1,2\n')
        self.assertTrue((root / 'other' / 'notes.txt').exists())
        self.assertEqual(os.readlink(root / 'lab' / 'link.py'), 'train.py')
        self.assertEqual(sorted(p.name for p in (self.home / 'code').iterdir()), [commit], 'no partial directory left')

    def test_code_root_in_a_subdirectory_keeps_the_repository_layout(self):
        made = self.prepare(self.repo / 'lab')
        self.assertEqual(made.prefix, 'lab')
        self.assertEqual(made.code_root, os.path.join(made.directory, 'lab'))
        self.assertTrue((Path(made.code_root) / 'train.py').is_file())
        self.assertEqual(sorted(os.listdir(made.directory)), ['lab'], 'only the code root is extracted')

    def test_code_paths_limit_what_is_extracted(self):
        made = self.prepare(code_paths=['lab/train.py', 'configs'])
        root = Path(made.code_root)
        self.assertTrue((root / 'lab' / 'train.py').is_file())
        self.assertTrue((root / 'configs' / 'k1.json').is_file())
        self.assertFalse((root / 'lab' / 'run.sh').exists())
        self.assertFalse((root / 'other').exists())
        self.assertFalse((root / 'README.md').exists())

    def test_code_paths_are_relative_to_a_code_root_in_a_subdirectory(self):
        made = self.prepare(self.repo / 'lab', ['data dir'])
        self.assertTrue((Path(made.code_root) / 'data dir' / 'table one.csv').is_file())
        self.assertFalse((Path(made.code_root) / 'train.py').exists())

    def test_code_path_missing_from_the_commit_is_a_clear_error(self):
        with self.assertRaises(SnapshotError) as caught:
            self.prepare(code_paths=['nowhere'])
        self.assertEqual(caught.exception.code, 'git-failed')
        self.assertIn('archive', str(caught.exception))
        self.assertIn('nowhere', str(caught.exception))
        self.assertEqual(os.listdir(self.home / 'code'), [], 'the partial directory is removed')

    def test_malformed_code_paths_are_refused(self):
        for value in (['../x'], ['a//b'], [], ['lab', 'lab'], ['/abs']):
            with self.subTest(value), self.assertRaises(SnapshotError) as caught:
                self.prepare(code_paths=value)
            self.assertEqual(caught.exception.code, 'invalid')

    def test_snapshot_is_read_only(self):
        made = self.prepare()
        root = Path(made.code_root)
        mode = lambda path: stat.S_IMODE(os.lstat(path).st_mode)  # noqa: E731
        self.assertEqual(mode(root), 0o555)
        self.assertEqual(mode(root / 'lab'), 0o555)
        self.assertEqual(mode(root / 'lab' / 'data dir'), 0o555)
        self.assertEqual(mode(root / 'lab' / 'train.py'), 0o444)
        self.assertEqual(mode(root / 'lab' / 'run.sh'), 0o555)
        if os.geteuid() != 0:
            with self.assertRaises(PermissionError):
                (root / 'lab' / 'new.py').write_text('x')

    def test_dirty_tracked_file_is_refused_and_named(self):
        self.write('lab/train.py', 'print("changed")\n')
        with self.assertRaises(SnapshotError) as caught:
            self.prepare()
        self.assertEqual(caught.exception.code, 'dirty')
        self.assertEqual(caught.exception.files, ['lab/train.py'])
        self.assertIn('lab/train.py', str(caught.exception))
        self.assertFalse((self.home / 'code').exists(), 'nothing is made for a refused run')

    def test_index_flags_cannot_hide_tracked_edits_or_change_the_real_index(self):
        code = self.repo / 'lab'
        index = self.repo / '.git/index'
        self.assertFalse(snapshot.changed_since(code, self.head()))  # Warm the ordinary index.
        for flag in ('assume-unchanged', 'skip-worktree'):
            with self.subTest(flag=flag):
                name = 'lab/data dir/table one.csv'
                self.git('update-index', '--' + flag, name)
                original = index.read_bytes()
                self.assertFalse(snapshot.changed_since(code, self.head()))
                self.write(name, 'a,b\n3,4\n')
                self.assertEqual(snapshot.changed_since(code, self.head()), {'data dir/table one.csv'})
                self.prepare(code, ['train.py'])
                with self.assertRaises(SnapshotError) as caught:
                    self.prepare(code)
                self.assertEqual(caught.exception.files, ['data dir/table one.csv'])
                self.assertEqual(index.read_bytes(), original)
                self.write(name, 'a,b\n1,2\n')
                self.assertFalse(snapshot.changed_since(code, self.head()))
                self.git('update-index', '--no-' + flag, name)

    def test_missing_sparse_path_and_hidden_link_edit_are_distinct(self):
        self.git('update-index', '--skip-worktree', 'lab/train.py')
        (self.repo / 'lab/train.py').unlink()
        self.assertFalse(snapshot.changed_since(self.repo, self.head()))
        self.git('update-index', '--assume-unchanged', 'lab/link.py')
        (self.repo / 'lab/link.py').unlink()
        os.symlink('../README.md', self.repo / 'lab/link.py')
        self.assertEqual(snapshot.changed_since(self.repo, self.head()), {'lab/link.py'})

    def test_hidden_change_in_a_linked_worktree_stays_local(self):
        linked = self.base / 'parallel'
        self.git('worktree', 'add', '--detach', str(linked))
        self.git('update-index', '--assume-unchanged', 'lab/train.py', cwd=linked)
        (linked / 'lab/train.py').unlink()
        self.assertEqual(snapshot.changed_since(linked, self.head()), {'lab/train.py'})
        self.assertFalse(snapshot.changed_since(self.repo, self.head()))

    def test_private_index_failure_cannot_certify_an_unchanged_checkout(self):
        self.git('update-index', '--assume-unchanged', 'lab/train.py')
        with mock.patch.object(snapshot.tempfile, 'TemporaryDirectory', side_effect=OSError('full')):
            with self.assertRaisesRegex(SnapshotError, 'temporary storage') as caught:
                snapshot.changed_since(self.repo, self.head())
        self.assertEqual(caught.exception.code, 'git-failed')

    def test_staged_and_deleted_files_are_dirty_and_named_relative_to_the_code_root(self):
        self.write('lab/data dir/table one.csv', 'changed\n')
        self.git('add', 'lab/data dir/table one.csv')
        (self.repo / 'lab' / 'run.sh').unlink()
        with self.assertRaises(SnapshotError) as caught:
            self.prepare(self.repo / 'lab')
        self.assertEqual(sorted(caught.exception.files), ['data dir/table one.csv', 'run.sh'])

    def test_refusal_names_at_most_ten_files(self):
        for index in range(12):
            self.write(f'many/f{index:02}.txt', 'a\n')
        self.commit('many')
        for index in range(12):
            self.write(f'many/f{index:02}.txt', 'b\n')
        with self.assertRaises(SnapshotError) as caught:
            self.prepare()
        message = str(caught.exception)
        self.assertIn('many/f09.txt', message)
        self.assertNotIn('many/f10.txt', message)
        self.assertIn('and 2 more', message)
        self.assertEqual(len(caught.exception.files), 12)

    def test_changes_outside_the_code_paths_do_not_make_the_run_dirty(self):
        self.write('other/notes.txt', 'changed\n')
        made = self.prepare(code_paths=['lab'])
        self.assertTrue((Path(made.code_root) / 'lab' / 'train.py').is_file())
        with self.assertRaises(SnapshotError):
            self.prepare()

    def test_untracked_file_is_ignored(self):
        self.write('lab/scratch.py', 'untracked\n')
        made = self.prepare()
        self.assertFalse((Path(made.code_root) / 'lab' / 'scratch.py').exists())

    def test_scratch_uses_the_code_root_in_place_and_writes_nothing(self):
        self.write('lab/train.py', 'print("changed")\n')
        with mock.patch.object(snapshot.subprocess, 'run', wraps=subprocess.run) as run:
            made = self.prepare(self.repo / 'lab', scratch=True)
        self.assertTrue(made.scratch)
        self.assertEqual(made.code_root, str(self.repo / 'lab'))
        self.assertIsNone(made.directory)
        self.assertEqual(made.commit, self.head())
        self.assertFalse(self.home.exists(), 'a scratch run does not touch the snapshot directory')
        self.assertFalse(any('archive' in call.args[0] for call in run.call_args_list))

    def test_existing_snapshot_is_reused_without_running_git_archive(self):
        first = self.prepare()
        with mock.patch.object(snapshot.subprocess, 'run', wraps=subprocess.run) as run:
            second = self.prepare()
        self.assertEqual(first, second)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertTrue(commands, 'Git is still asked for the commit')
        self.assertFalse(any('archive' in command for command in commands), commands)

    def test_file_identity_uses_git_bytes_once_across_revisions(self):
        first = self.head()
        self.write('README', 'unrelated')
        second = self.commit('Keep the same blob')
        blob = self.git('rev-parse', 'HEAD:lab/train.py')
        expected = blob, hashlib.sha256(b'print("train")\n').hexdigest()
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            for commit in (first, second, first):
                self.assertEqual(snapshot.file_identity_at(self.repo, commit, 'lab/train.py', 100), expected)
            reads = [call for call in git.call_args_list if 'cat-file' in call.args]
            self.assertEqual(len(reads), 1)
        with self.assertRaises(SnapshotError):
            snapshot.file_identity_at(self.repo, second, 'lab/train.py', 2)
        self.assertEqual(snapshot.file_identity_at(self.repo, first, 'README', 100), (None, None))

    def test_mismatched_blob_bytes_never_enter_the_digest_cache(self):
        commit = self.head()
        git = snapshot._git

        def corrupt(directory, purpose, *args, **kwargs):
            if args[0] == 'cat-file':
                return b'print("other")\n'
            return git(directory, purpose, *args, **kwargs)

        with mock.patch.object(snapshot, '_git', side_effect=corrupt), self.assertRaises(SnapshotError):
            snapshot.file_identity_at(self.repo, commit, 'lab/train.py', 100)
        self.assertEqual(snapshot.file_identity_at(self.repo, commit, 'lab/train.py', 100)[1],
                         hashlib.sha256(b'print("train")\n').hexdigest())

    def test_missing_blob_is_unknown_even_after_a_verified_read(self):
        self.write('label.jsonl', 'label')
        commit = self.commit('Label')
        blob, _ = snapshot.file_identity_at(self.repo, commit, 'label.jsonl', 100)
        (self.repo / '.git/objects' / blob[:2] / blob[2:]).unlink()
        with self.assertRaises(SnapshotError):
            snapshot.file_identity_at(self.repo, commit, 'label.jsonl', 100)

    def test_historical_reads_always_use_the_actual_commit_tree_and_blob(self):
        cited = self.head()
        self.write('lab/train.py', 'print("replacement")\n')
        changed = self.commit('Different implementation')
        for suffix in ('', '^{tree}', ':lab/train.py'):
            original, replacement = (self.git('rev-parse', rev + suffix) for rev in (cited, changed))
            with self.subTest(suffix=suffix):
                self.git('replace', original, replacement)
                try:
                    self.assertEqual(snapshot.file_at(self.repo / 'lab', cited, 'train.py', 100)[1],
                                     b'print("train")\n')
                    self.assertIn('lab/train.py', snapshot.changed_since(self.repo, cited))
                finally:
                    self.git('replace', '-d', original)

    def test_archive_ignores_local_attributes_and_refs_and_honours_the_commit(self):
        self.write('lab/train.py', 'revision=$Format:%H$ refs=$Format:%D$\n')
        self.write('.gitattributes', 'lab/train.py export-subst\n')
        commit = self.commit('Use archive substitutions')
        self.write('.git/info/attributes', 'lab/train.py export-ignore\n')
        self.git('branch', 'local')
        self.git('update-ref', 'refs/remotes/peer/topic', commit)
        first = self.prepare()
        (self.repo / '.git/info/attributes').unlink()
        self.git('tag', 'other')
        self.assertEqual(first, self.prepare())
        cold = snapshot.prepare(self.repo, home=self.base / 'cold')
        for made in (first, cold):
            self.assertEqual((Path(made.code_root) / 'lab/train.py').read_text(), f'revision={commit} refs=\n')

    def test_archive_shorthand_uses_full_object_ids_and_replaces_short_receipts(self):
        parent = self.head()
        self.write('lab/train.py', '$Format:%h|%t|%p$\n')
        self.write('.gitattributes', 'lab/train.py export-subst\n')
        commit = self.commit('Substitute commit, tree and parent')
        tree = self.git('rev-parse', 'HEAD^{tree}')
        full = f'{commit}|{tree}|{parent}\n'
        self.git('config', 'core.abbrev', '5')
        first = self.prepare()
        directory = Path(first.directory)
        path = directory / 'lab/train.py'
        self.assertEqual(path.read_text(), full)
        path.chmod(0o644)
        path.write_text(f'{commit[:7]}|{tree[:7]}|{parent[:7]}\n')
        path.chmod(0o444)
        receipt = self.home / 'code-integrity' / directory.name
        receipt.write_text('v2:' + snapshot.integrity.tree_digest(directory, snapshot=True))
        self.git('config', 'core.abbrev', '12')
        for made in (self.prepare(), snapshot.prepare(self.repo, home=self.base / 'cold')):
            self.assertEqual((Path(made.code_root) / 'lab/train.py').read_text(), full)
        self.assertTrue(receipt.read_text().startswith('v3:'))

    def dated_commit(self):
        self.write('lab/train.py', '$Format:%ar|%cr|%ah|%ch|%H|%D$\n')
        self.write('.gitattributes', 'lab/train.py export-subst\n')
        # Set explicit dates after the test helper removes inherited Git variables.
        # Human dates can include a weekday when local and UTC dates differ.
        self.git('add', '-A')
        self.git('commit', '-qm', 'Substitute dates as of the commit', date='2020-01-01T00:00:00Z')
        self.assertEqual(self.git('log', '-1', '--format=%at %ct'), '1577836800 1577836800')
        return self.head()

    def test_archive_dates_are_fixed_and_old_clock_receipts_are_replaced(self):
        commit = self.dated_commit()
        with mock.patch.dict(os.environ, GIT_TEST_DATE_NOW='1700000000'):
            first = self.prepare()
        directory = Path(first.directory)
        receipt = self.home / 'code-integrity' / directory.name
        # Simulate a valid pre-upgrade receipt for an archive extracted at a different time.
        file = directory / 'lab/train.py'
        file.chmod(0o644)
        file.write_text('4 years ago\n')
        file.chmod(0o444)
        receipt.write_text(snapshot.integrity.tree_digest(directory, snapshot=True))
        with mock.patch.dict(os.environ, GIT_TEST_DATE_NOW='1800000000'):
            repaired = self.prepare()
            cold = snapshot.prepare(self.repo, home=self.base / 'cold')
        for made in (repaired, cold):
            self.assertEqual((Path(made.code_root) / 'lab/train.py').read_text(),
                             '0 seconds ago|' * 4 + commit + '|\n')
        self.assertEqual(repaired, self.prepare())

    def test_git_without_clock_control_cannot_certify_an_archive(self):
        self.dated_commit()
        real_run = subprocess.run

        def without_control(*args, **kwargs):
            kwargs['env'].pop('GIT_TEST_DATE_NOW', None)
            return real_run(*args, **kwargs)

        with mock.patch.object(snapshot.subprocess, 'run', side_effect=without_control):
            with self.assertRaisesRegex(SnapshotError, 'archive clock'):
                self.prepare()

    def test_repair_checks_modes_links_bytes_and_membership(self):
        root = Path(self.prepare().code_root) / 'lab'
        root.chmod(0o755)
        (root / 'link.py').unlink()
        (root / 'link.py').symlink_to('run.sh')
        (root / 'run.sh').chmod(0o444)
        (root / 'train.py').chmod(0o644)
        (root / 'train.py').write_text('print("wrong")\n')
        (root / 'train.py').chmod(0o444)
        (root / 'extra.py').touch()
        self.prepare()
        self.assertTrue(os.access(root / 'run.sh', os.X_OK))
        self.assertFalse((root / 'extra.py').exists())
        self.assertEqual((root / 'link.py').read_text(), 'print("train")\n')

    def test_distinct_roots_at_one_commit_never_share_partial_archives(self):
        first = self.prepare(self.repo / 'lab')
        second = self.prepare(self.repo / 'other')
        whole = self.prepare()
        self.assertEqual(len({first.directory, second.directory, whole.directory}), 3)
        self.assertTrue((Path(second.code_root) / 'notes.txt').is_file())
        self.assertTrue((Path(whole.code_root) / 'configs/k1.json').is_file())

    def test_different_code_paths_at_one_commit_make_different_snapshots(self):
        commit = self.head()
        narrow = self.prepare(code_paths=['configs'])
        wide = self.prepare(code_paths=['configs', 'lab'])
        self.assertNotEqual(narrow.directory, wide.directory)
        self.assertRegex(os.path.basename(narrow.directory), f'^{commit}-[0-9a-f]{{12}}$')
        self.assertFalse((Path(narrow.code_root) / 'lab').exists())
        self.assertTrue((Path(wide.code_root) / 'lab' / 'train.py').is_file())
        whole = self.prepare()
        self.assertEqual(os.path.basename(whole.directory), commit)
        self.assertEqual(len(os.listdir(self.home / 'code')), 3)

    def test_same_code_paths_in_another_order_share_one_snapshot(self):
        first = self.prepare(code_paths=['lab', 'configs'])
        with mock.patch.object(snapshot.subprocess, 'run', wraps=subprocess.run) as run:
            second = self.prepare(code_paths=['configs', 'lab'])
        self.assertEqual(first.directory, second.directory)
        self.assertFalse(any('archive' in call.args[0] for call in run.call_args_list))
        digest = hashlib.sha256(b'configs\nlab').hexdigest()[:12]
        self.assertEqual(os.path.basename(first.directory), f'{self.head()}-{digest}')

    def test_leftover_partial_directory_is_not_taken_for_a_snapshot(self):
        commit = self.head()
        leftover = self.home / 'code' / f'.partial-{commit}-crashed'
        leftover.mkdir(parents=True)
        (leftover / 'half.txt').write_text('half')
        made = self.prepare()
        self.assertEqual(made.directory, str(self.home / 'code' / commit))
        self.assertTrue((Path(made.code_root) / 'lab' / 'train.py').is_file())
        self.assertFalse((Path(made.code_root) / 'half.txt').exists())

    def test_build_that_loses_the_race_uses_the_existing_snapshot(self):
        commit = self.head()
        real_rename = os.rename
        renames = []

        def rename_after_another_build(source, target):
            # Another build finishes first: its complete snapshot is in place before ours is renamed.
            renames.append(source)
            if len(renames) == 1:
                snapshot.prepare(self.repo, None, home=self.home)
            return real_rename(source, target)

        with mock.patch.object(snapshot.os, 'rename', side_effect=rename_after_another_build):
            made = self.prepare()
        self.assertEqual(made.directory, str(self.home / 'code' / commit))
        self.assertEqual(len(renames), 2, 'both builds tried to put their snapshot in place')
        self.assertEqual(os.listdir(self.home / 'code'), [commit], 'the losing build discarded its directory')
        self.assertTrue((Path(made.code_root) / 'lab' / 'train.py').is_file())

    def test_directory_outside_a_work_tree_is_refused(self):
        outside = self.base / 'not a repo'
        outside.mkdir()
        with self.assertRaises(SnapshotError) as caught:
            self.prepare(outside)
        self.assertEqual(caught.exception.code, 'not-in-git')
        self.assertIn('scratch', str(caught.exception))
        made = self.prepare(outside, scratch=True)
        self.assertTrue(made.scratch)
        self.assertEqual(made.commit, '')

    def test_repository_without_a_commit_is_a_clear_error(self):
        empty = self.base / 'empty repo'
        empty.mkdir()
        self.git('init', '-q', cwd=empty)
        with self.assertRaises(SnapshotError) as caught:
            self.prepare(empty)
        self.assertEqual(caught.exception.code, 'no-commit')
        self.assertTrue(str(caught.exception).startswith('Git could not read the commit HEAD names'))

    def test_archive_entries_outside_the_snapshot_are_refused(self):
        cases = (('../escape.txt', tarfile.REGTYPE), ('/abs.txt', tarfile.REGTYPE),
                 ('dev', tarfile.CHRTYPE), ('out', tarfile.SYMTYPE))
        for index, (name, kind) in enumerate(cases):
            with self.subTest(name):
                target = self.base / f'extract {index}'
                target.mkdir()
                archive = tempfile.TemporaryFile()
                self.addCleanup(archive.close)
                with tarfile.open(fileobj=archive, mode='w') as tar:
                    member = tarfile.TarInfo(name)
                    member.type = kind
                    if kind == tarfile.SYMTYPE:
                        member.linkname = '../../outside'
                    tar.addfile(member, None if kind != tarfile.REGTYPE else io.BytesIO(b''))
                archive.seek(0)
                with self.assertRaises(SnapshotError) as caught:
                    snapshot._extract(archive, str(target))
                self.assertEqual(caught.exception.code, 'unsafe-archive')
                self.assertFalse((self.base / 'escape.txt').exists())

    def test_symbolic_link_inside_the_archive_is_kept(self):
        made = self.prepare(code_paths=['lab'])
        link = Path(made.code_root) / 'lab' / 'link.py'
        self.assertTrue(link.is_symlink())
        self.assertEqual(link.read_text(), 'print("train")\n')

    def test_git_failure_is_an_error_naming_its_purpose(self):
        with mock.patch.object(snapshot.subprocess, 'run',
                               side_effect=subprocess.TimeoutExpired(['git'], snapshot.GIT_SECONDS)):
            with self.assertRaises(SnapshotError) as caught:
                self.prepare()
        self.assertEqual(caught.exception.code, 'not-in-git')
        with mock.patch.object(snapshot.subprocess, 'run', side_effect=FileNotFoundError('git')):
            with self.assertRaises(SnapshotError) as caught:
                snapshot._git(self.repo, 'read the commit', 'rev-parse', 'HEAD')
        self.assertIn('read the commit', str(caught.exception))
        self.assertIn('not found', str(caught.exception))

    def test_git_is_run_without_a_shell_with_locks_off_and_a_time_limit(self):
        with mock.patch.object(snapshot.subprocess, 'run', wraps=subprocess.run) as run:
            self.prepare()
        for call in run.call_args_list:
            command = call.args[0]
            self.assertIsInstance(command, list)
            self.assertEqual(command[:3], ['git', '-C', command[2]])
            self.assertFalse(call.kwargs.get('shell'))
            self.assertEqual(call.kwargs['env']['GIT_OPTIONAL_LOCKS'], '0')
            self.assertEqual(call.kwargs['timeout'], 600 if 'archive' in command else 60)
        self.assertTrue(any('archive' in call.args[0] for call in run.call_args_list))


class ChangedSince(Repository):
    def test_one_read_keeps_the_original_head_across_a_later_commit(self):
        producer = self.head()
        original = (self.repo/'lab/train.py').read_text()
        self.write('lab/train.py', 'print("other")\n')
        selected = self.commit('changed')
        self.write('lab/run.sh', '# local edit\n')
        tree = snapshot.WorkTree(self.repo/'lab')
        self.assertEqual(snapshot.changed_since(self.repo/'lab', selected, tree=tree), {'run.sh'})
        self.write('lab/train.py', original)
        self.commit('restore the producer while inspecting')
        self.assertEqual(snapshot.changed_since(self.repo/'lab', producer, tree=tree), {'run.sh', 'train.py'})
        self.assertEqual(snapshot.changed_since(self.repo/'lab', producer), {'run.sh'})

    def test_batch_reports_paths_per_producer_in_one_git_call(self):
        first = self.head()
        self.write('other/notes.txt', 'updated\n')
        second = self.commit('outside the code root')
        self.git('mv', 'lab/train.py', 'lab/renamed.py')
        self.write('lab/M', 'a status letter')
        self.write('lab/'+first+' '+second, 'like a header')
        self.write('lab/one\ntwo', 'several lines')
        third = self.commit('change files')
        self.write('README.md', 'notes\n')
        target = self.commit('same code as third')
        expected = {'train.py', 'renamed.py', 'M', first+' '+second, 'one\ntwo'}
        with mock.patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            revisions = snapshot.RevisionChanges(self.repo/'lab', target, {first, second, third})
            self.assertEqual(revisions.since(first), expected)
            self.assertEqual(revisions.since(second), expected)
            self.assertEqual(revisions.since(third), set())
        self.assertEqual(git.call_count, 1)
        self.assertIn('diff-tree', git.call_args.args)

    def test_missing_producer_never_means_unchanged(self):
        producer = self.head()
        self.write('lab/train.py', 'changed')
        target = self.commit('second')
        missing = 'f' * len(producer)
        revisions = snapshot.RevisionChanges(self.repo, target, {producer, missing})
        self.assertEqual(revisions.since(producer), {'lab/train.py'})
        with self.assertRaises(SnapshotError) as caught:
            revisions.since(missing)
        self.assertEqual(caught.exception.code, 'unknown-commit')

    def test_invalid_batch_falls_back_to_individual_comparisons(self):
        producer = self.head()
        self.write('lab/train.py', 'changed')
        target = self.commit('second')
        header = f'{producer} {target}'.encode()
        git = snapshot._git
        for response in (b'', header, header+b'\0D\0', header+b'\0?\0foo\0', header+b'\0M\0foo',
                         header+b'\0'+header+b'\0', f'{target} {producer}\0'.encode()):
            def truncated(*args, **kwargs):
                return response if 'diff-tree' in args else git(*args, **kwargs)
            with self.subTest(response=response), mock.patch.object(snapshot, '_git', truncated):
                revisions = snapshot.RevisionChanges(self.repo, target, {producer})
                self.assertEqual(revisions.since(producer), {'lab/train.py'})


    def test_no_change(self):
        self.assertEqual(snapshot.changed_since(self.repo, self.head()), set())

    def test_committed_change_relative_to_the_code_root(self):
        before = self.head()
        self.write('lab/train.py', 'print("new")\n')
        self.write('other/notes.txt', 'changed\n')
        self.commit('second')
        self.assertEqual(snapshot.changed_since(self.repo, before), {'lab/train.py', 'other/notes.txt'})
        self.assertEqual(snapshot.changed_since(self.repo / 'lab', before), {'train.py'})

    def test_uncommitted_change_to_a_tracked_file(self):
        before = self.head()
        self.write('lab/data dir/table one.csv', 'changed\n')
        self.write('lab/untracked.py', 'new\n')
        self.write('other/notes.txt', 'changed\n')
        self.assertEqual(snapshot.changed_since(self.repo / 'lab', before), {'data dir/table one.csv'})

    def test_renamed_file_names_both_paths(self):
        before = self.head()
        self.git('mv', 'lab/train.py', 'lab/fit.py')
        self.assertEqual(snapshot.changed_since(self.repo / 'lab', before), {'train.py', 'fit.py'})
        self.commit('rename')
        self.assertEqual(snapshot.changed_since(self.repo / 'lab', before), {'train.py', 'fit.py'})

    def test_commit_git_no_longer_has(self):
        with self.assertRaises(SnapshotError) as caught:
            snapshot.changed_since(self.repo, 'f' * 40)
        self.assertEqual(caught.exception.code, 'unknown-commit')
        self.assertIn('f' * 40, str(caught.exception))

    def test_commit_must_be_a_full_id(self):
        for value in ('HEAD', '--output=x', 'abc'):
            with self.subTest(value), self.assertRaises(SnapshotError) as caught:
                snapshot.changed_since(self.repo, value)
            self.assertEqual(caught.exception.code, 'invalid')


if __name__ == '__main__':
    unittest.main()
