"""Offline receipt diagnostics must not trust the archive or touch a project store."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tuldok_project import integrity, project_backup, v1


class BackupGuidance(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.payload = self.root / 'payload'
        self.receipt = self.root / 'backup.json'
        (self.payload / 'products' / ('a'*32) / 'runs').mkdir(parents=True)
        self.dump = self.payload / 'history.dump'
        self.dump.write_bytes(b'original')
        (self.payload / 'project.bundle').touch()
        self.report = dict(format=project_backup.FORMAT, project='a'*32, revision='b'*40, folder='.',
                           runs=0, products=0, checkpoints=0, warnings=[], payload_sha256=integrity.tree_digest(self.payload))
        self.digest = self.save(self.report)

    def save(self, fields):
        report = project_backup._seal(fields)
        self.receipt.write_text(json.dumps(report))
        return report['sha256']

    def refused(self, hint, expected=None):
        with self.assertRaisesRegex(v1.Error, hint) as caught:
            v1.verify_backup(self.root, expect=expected)
        self.assertEqual(caught.exception.code, 'stale')
        message = str(caught.exception)
        for private in ('PRIVATE', self.digest, str(self.root), expected):
            if private:
                self.assertNotIn(private, message)
        return message

    def test_check_identity_before_suggesting_a_compatible_reader(self):
        self.assertEqual(v1.verify_backup(self.root, expect=self.digest)['sha256'], self.digest)
        with patch.object(integrity, 'tree_digest', side_effect=AssertionError('premature payload read')):
            for field in ('format', 'PRIVATE_FIELD'):
                fields = dict(self.report, **{field: 'PRIVATE_VALUE'})
                self.receipt.write_text(json.dumps(dict(fields, sha256=self.digest)))
                self.refused('receipt digest', self.digest)
                changed = self.save(fields)
                self.refused('separately', self.digest)
                self.refused('version', changed)
                self.refused('version')
            self.refused('receipt', self.save(dict(self.report, runs=True)))

    def test_directory_receipt_and_payload_have_distinct_actions(self):
        self.dump.write_bytes(b'modified')
        self.refused('payload', self.digest)
        self.receipt.write_text('PRIVATE_JSON')
        self.refused('read backup.json')
        self.receipt.unlink()
        self.refused('backup.json')
        self.save(self.report)
        (self.root / 'PRIVATE_FILE').touch()
        self.refused('backup.json')

    def test_recovery_and_both_commands_share_the_offline_refusal(self):
        dest = self.root / 'unused'
        expected = self.save(dict(self.report, PRIVATE_FIELD='PRIVATE_VALUE'))
        hint = self.refused('version', expected)
        with patch('tuldok_project.store.lock_project', side_effect=AssertionError('database access')), \
                patch.object(subprocess, 'run', side_effect=AssertionError('external command')):
            with self.assertRaises(v1.Error) as caught:
                v1.recover_project(self.root, dest, expect=expected, dsn='invalid')
        self.assertEqual(str(caught.exception), hint)
        for command in [('verify-backup', self.root), ('recover-project', self.root, dest)]:
            result = subprocess.run([sys.executable, '-m', 'tuldok_project', *command, '--expect', expected, '--json'],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr.strip()), (1, '', hint))
        self.assertFalse(dest.exists())

    def test_checkpoint_inventory_ignores_unpublished_slots_and_requires_a_boolean(self):
        output = self.payload / 'products' / self.report['project'] / 'runs' / ('c'*32) / 'output'
        stage = output / 'checkpoints-v1' / ('.writing-' + 'd'*32)
        stage.mkdir(parents=True)
        (stage / 'state').write_bytes(b'partial')
        digest = self.save(dict(self.report, runs=1, payload_sha256=integrity.tree_digest(self.payload)))
        result = v1.verify_backup(self.root, expect=digest, checkpoints=True)
        self.assertEqual(result['output_checkpoints'], [])
        with self.assertRaisesRegex(v1.Error, 'true or false'):
            v1.verify_backup(self.root, checkpoints=1)

    def test_checkpoint_inventory_validates_each_published_slot_even_in_an_intact_archive(self):
        from tuldok_log import checkpoints

        run = 'c' * 32
        output = self.payload / 'products' / self.report['project'] / 'runs' / run / 'output'
        output.mkdir(parents=True)
        with patch.dict('os.environ', TULDOK_RUN_ID=run):
            first = checkpoints.publish(output, 1, lambda f: f.write(b'good'), compatibility='v1')
        state = output / first.path
        for contents in (b'short', None, b'good'):
            with self.subTest(contents=contents):
                if contents is None:
                    state.unlink()
                else:
                    state.write_bytes(contents)
                    if contents == b'good':
                        with patch.dict('os.environ', TULDOK_RUN_ID='d'*32):
                            checkpoints.publish(output, 2, lambda f: f.write(b'other'), compatibility='v1')
                digest = self.save(dict(self.report, runs=1, payload_sha256=integrity.tree_digest(self.payload)))
                self.assertEqual(v1.verify_backup(self.root)['sha256'], digest)
                with self.assertRaisesRegex(v1.Error, 'published checkpoints'):
                    v1.verify_backup(self.root, expect=digest, checkpoints=True)
        state.write_bytes(b'tampered')
        result = subprocess.run([sys.executable, '-m', 'tuldok_project', 'verify-backup', self.root,
                                 '--expect', digest, '--checkpoints', '--json'],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('payload', result.stderr)
