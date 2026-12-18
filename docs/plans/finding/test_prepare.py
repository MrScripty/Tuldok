"""A participant receives only the Git history assigned to this trial."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def git(folder, *args):
    return subprocess.check_output(['git', '-C', folder, *args], text=True).strip()


def save(folder, text):
    (folder / 'study').write_text(text)
    git(folder, 'add', 'study')
    git(folder, '-c', 'user.name=Researcher', '-c', 'user.email=user@localhost',
        'commit', '-qm', text)
    return git(folder, 'rev-parse', 'HEAD')


class TrialHistory(unittest.TestCase):
    def setUp(self):
        scope = tempfile.TemporaryDirectory()
        self.addCleanup(scope.cleanup)
        self.root = Path(scope.name)
        self.source = self.root / 'original repository'
        git(self.root, 'init', '-q', '-b', 'main', str(self.source))
        save(self.source, 'prior')
        self.start = save(self.source, 'question')
        self.later = save(self.source, 'answer')
        git(self.source, 'tag', 'solution')
        git(self.source, 'switch', '-qc', 'other', self.start)
        self.other = save(self.source, 'other answer')
        (self.source / 'study').write_text('still editing')

    def prepare(self, name, source, revision):
        dest = self.root / name
        subprocess.run(['bash', Path(__file__).with_name('prepare.sh'), dest, source, revision, 'standalone'],
                       env=dict(os.environ, APP='', DATA='', CPU=sys.executable, TU_PYTHON=sys.executable),
                       capture_output=True, check=True)
        return dest / 'work'

    def assert_history(self, folder, name, base, tip):
        self.assertEqual(git(folder, 'rev-parse', 'HEAD'), tip)
        self.assertEqual(git(folder, 'for-each-ref', '--format=%(refname)'), 'refs/heads/attempt-' + name)
        self.assertEqual(git(folder, 'remote'), '')
        self.assertFalse((folder / '.git/objects/info/alternates').exists())
        self.assertEqual(git(folder, 'status', '--porcelain'), '')
        observed = git(folder, 'cat-file', '--batch-all-objects', '--batch-check=%(objectname)')
        expected = git(base, 'rev-list', '--objects', '--no-object-names', tip)
        self.assertEqual(set(observed.splitlines()), set(expected.splitlines()))

    def test_author_and_recipient_each_get_only_their_assigned_history(self):
        author = self.prepare('a1', self.source, self.start[:10])
        self.assert_history(author, 'a1', self.source, self.start)
        self.assertEqual((author / 'study').read_text(), 'question')
        self.assertEqual((self.source / 'study').read_text(), 'still editing')
        delivery = save(author, 'independent answer')
        recipient = self.prepare('p1', author, 'HEAD')
        self.assert_history(recipient, 'p1', author, delivery)
        self.assertEqual((recipient / 'study').read_text(), 'independent answer')

    def test_refuse_to_overwrite_an_attempt(self):
        first = self.prepare('a1', self.source, self.start)
        with self.assertRaises(subprocess.CalledProcessError):
            self.prepare('a1', self.source, self.later)
        self.assertEqual(git(first, 'rev-parse', 'HEAD'), self.start)
