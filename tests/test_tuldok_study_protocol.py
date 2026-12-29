"""Recover documentary history without granting execution authority or opening the store."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import case_notes, replay, snapshot, v1


class StudyProtocol(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root/'project'
        self.identity = v1.initialize(self.folder, 'Protocol example')['id']
        self.notes = self.folder/'notes'
        self.notes.mkdir(exist_ok=True)
        self.plan = self.notes/'protocol.md'
        self.report = self.notes/'trial.md'
        self.git('init', '-q')
        self.git('config', 'user.email', 'example@localhost')
        self.git('config', 'user.name', 'Example')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.root, *args], text=True).strip()

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-qm', 'Record an intervention')
        return self.git('rev-parse', 'HEAD')

    def deliver(self, *revisions):
        runs = {f'steps/fit{i}': dict(run=f'{i:032x}', commit=commit, files={'cases': 'd'*64})
                for i, commit in enumerate(revisions, 1)}
        saved = dict(format='tuldok_replay_v1', project=self.identity, validation=list(runs),
                     final=[], validation_inputs='a'*64, all_inputs='b'*64, runs=runs)
        fields = dict(question='Did the treatment help?', outcome='Uncertain.', evidence='Two fits.',
                      limitation='Small panel.', next_experiment='Try new seeds.')
        lines = case_notes.study_intro(saved, fields, 'project', {}, self.report.name)
        self.report.write_text('\n'.join([*lines, replay.block(replay.FENCE, saved)]))
        return self.commit()

    def read(self):
        return v1.read_decision(self.folder, note=self.report.name, protocol=self.plan.name)

    def test_distinguishes_missing_earlier_and_current_with_one_head_and_shared_text(self):
        missing = self.commit()
        self.plan.write_bytes(b'First\r\n')
        first = self.commit()
        self.plan.write_text('First\n')
        second = self.commit()
        commit = self.deliver(missing, first, second, second)
        self.report.write_text('uncommitted')
        self.plan.write_text('uncommitted')
        with patch.object(snapshot, 'head', wraps=snapshot.head) as head, patch('psycopg.connect', side_effect=AssertionError):
            record = self.read()
        head.assert_called_once()
        self.assertEqual(record['commit'], commit)
        self.assertEqual(record['study']['state'], 'unchecked')
        self.assertEqual(len(record['study']['cited_runs']), 4)
        p = record['protocol']
        self.assertEqual(p['history'][missing], dict(state='no-regular-file', sha256=None))
        self.assertEqual(p['history'][first]['state'], 'different')
        self.assertEqual(p['history'][second], dict(state='same', sha256=p['sha256']))
        self.assertEqual(p['versions'], {hashlib.sha256(s.encode()).hexdigest(): s for s in ('First\r\n', 'First\n')})
        args = ('saved-case', self.folder, '--protocol', self.plan.name, '--note', self.report.name)
        self.assertEqual(json.loads(run(*args, database=False).stdout), record)
        text = run(*args, '--summary', database=False).stdout
        self.assertIn(first, text)
        self.assertIn('different', text)
        self.assertNotIn('uncommitted', text)
        for bad in [('--check', 'a'*64), ('--protocol', 'other.md'), ('--view',)]:
            self.assertEqual(run(*args, *bad, database=False).returncode, 2)

    def test_refuse_missing_commits_unrelated_history_and_foreign_manifest(self):
        original = self.commit()
        self.plan.write_text('Private branch')
        other = self.commit()
        self.git('checkout', '-q', '--detach', original)
        self.notes.mkdir(exist_ok=True)
        self.plan.write_text('New protocol')
        for revision in ('1'*40, other):
            self.deliver(revision)
            with self.assertRaisesRegex(v1.Error, 'ancestor'):
                self.read()
        manifest = self.folder/'tuldok.json'
        before = manifest.read_bytes()
        manifest.write_text(json.dumps(dict(json.loads(before), id='2'*32)))
        foreign = self.commit()
        manifest.write_bytes(before)
        self.deliver(foreign)
        with self.assertRaisesRegex(v1.Error, 'identity'):
            self.read()

    def test_no_guessing_from_links_or_invalid_protocols(self):
        (self.root/'other').write_text('Not a protocol')
        self.plan.symlink_to('../../other')
        cited = self.commit()
        self.deliver(cited)
        with self.assertRaisesRegex(v1.Error, 'regular file'):
            self.read()
        self.plan.unlink()
        for text in (b'bad\x00', b'x'*65537, b'\xff'):
            self.plan.write_bytes(text)
            self.commit()
            with self.assertRaises(v1.Error):
                self.read()
        self.plan.write_text('New protocol')
        self.commit()
        p = self.read()['protocol']
        self.assertEqual(p['history'][cited]['state'], 'no-regular-file')
        self.assertNotIn('Not a protocol', p['versions'].values())
        for bad in ('../outside.md', 'sub/name.md', 'trial.md', '', 1):
            with self.assertRaises(v1.Error):
                v1.read_decision(self.folder, note='trial.md', protocol=bad)
        with self.assertRaises(v1.Error):
            v1.read_decision(self.folder, protocol='protocol.md', include_handoff=True)

    def test_bounds_apply_to_the_entire_requested_history(self):
        revisions = []
        for i in range(17):
            self.plan.write_text(str(i))
            revisions.append(self.commit())
        self.deliver(*revisions)
        with self.assertRaisesRegex(v1.Error, '16 cited'):
            self.read()
        revisions = []
        for i in range(4):
            self.plan.write_text(str(i)*65536)
            revisions.append(self.commit())
        self.deliver(*revisions)
        with self.assertRaisesRegex(v1.Error, '256 KiB'):
            self.read()

    def test_corrupt_commit_cannot_be_substituted_by_a_valid_local_study(self):
        self.plan.write_text('Initial plan')
        cited = self.commit()
        self.deliver(cited)
        good = self.report.read_text()
        self.report.write_text(good.replace('Two fits.', 'Other fits.'))
        self.commit()
        self.report.write_text(good)
        self.assertIn('study', v1.read_decision(self.folder, note=self.report.name))
        with self.assertRaisesRegex(v1.Error, 'intact study'):
            self.read()
