"""Read the Git history of a trusted project backup before it appears in any library."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import FIXTURE
from test_tuldok_refresh_map import commit
from tuldok_project import integrity, project_backup, research_collection, saved_products, study_sources, v1


class BackupSource(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.archive = self.root / 'backup'
        self.payload = self.archive / 'payload'
        self.target = self.root / 'new checkout'
        source = self.root / 'source'
        shutil.copytree(FIXTURE, source / 'experiment')
        self.project = json.loads((source / 'experiment/project/tuldok.json').read_bytes())['id']
        commit(source)
        self.git(source, 'branch', '-M', 'baseline')
        self.git(source, 'checkout', '-qb', 'trial/測定')
        (source / 'notes').write_text('trial')
        commit(source, 'trial')
        self.git(source, 'tag', 'result')
        self.git(source, 'branch', 'alias')
        (self.payload / 'products' / self.project / 'runs').mkdir(parents=True)
        (self.payload / 'history.dump').write_bytes(b'never execute this')
        self.git(source, 'bundle', 'create', self.payload / 'project.bundle', 'HEAD', '--branches', '--tags')
        self.fields = dict(format=project_backup.FORMAT, project=self.project, revision=self.git(source, 'rev-parse', 'HEAD'),
                           branch='trial/測定', folder='experiment/project', runs=0, products=0, checkpoints=0,
                           warnings=[], payload_sha256=integrity.tree_digest(self.payload))
        self.seal()
        shutil.rmtree(source)

    def git(self, repo, *args):
        return subprocess.check_output(['git', '-C', repo, *args], text=True).strip()

    def seal(self):
        report = project_backup._seal(self.fields)
        (self.archive / 'backup.json').write_text(json.dumps(report))
        self.digest = report['sha256']

    def restore(self):
        return v1.recover_project(self.archive, self.target, expect=self.digest, source_only=True)

    def test_without_library_driver_or_external_database(self):
        command = [sys.executable, '-S', '-m', 'tuldok_project', 'recover-project', self.archive,
                   self.target, '--expect', self.digest, '--source-only', '--json']
        result = subprocess.run(command, env=dict(os.environ, TULDOK_DATABASE_URL='invalid'),
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['format'], 'tuldok_source_recovery_v1')
        self.assertEqual(report['backup'], self.digest)
        self.assertEqual(report['branch'], 'trial/測定')
        self.assertEqual(report['warnings'], [])
        self.assertNotIn('runs', report)
        self.assertEqual(Path(report['manifest']), self.target / 'experiment/project/tuldok.json')
        self.assertEqual(self.git(self.target, 'branch', '--show-current'), report['branch'])
        self.assertEqual(self.git(self.target, 'rev-parse', 'result'), self.fields['revision'])
        self.assertEqual(self.git(self.target, 'remote'), '')
        library = self.root / 'new.json'
        self.assertEqual(research_collection.refresh(library, [self.target], branches=True)['studies'], 2)
        with self.assertRaises(v1.Error):
            self.restore()
        self.assertEqual(self.git(self.target, 'status', '--porcelain'), '')

    def test_legacy_branch_warning_and_deliberate_detach(self):
        self.fields.pop('branch')
        self.seal()
        self.assertIn('branch', self.restore()['warnings'][0])
        self.target = self.root / 'another'
        self.fields['branch'] = None
        self.seal()
        self.assertIsNone(self.restore()['branch'])
        self.assertEqual(self.git(self.target, 'branch', '--show-current'), '')

    def test_refuse_wrong_digest_folder_branch_and_changed_payload(self):
        for digest in (None, 'a'*64):
            with self.assertRaises(v1.Error):
                v1.recover_project(self.archive, self.target, expect=digest, source_only=True)
        with self.assertRaises(v1.Error):
            v1.recover_project(self.archive, self.target, expect=self.digest, source_only=1)
        with self.assertRaises(v1.Error):
            v1.recover_project(self.archive, self.archive / 'oops', expect=self.digest, source_only=True)
        for key, value in [('folder', 'experiment'), ('project', 'a'*32), ('branch', 'baseline')]:
            with patch.dict(self.fields, {key: value}):
                self.seal()
                with self.assertRaises(v1.Error):
                    self.restore()
        self.seal()
        (self.payload / 'history.dump').write_text('changed')
        with self.assertRaises(v1.Error):
            self.restore()
        self.assertFalse(self.target.exists())

    def test_copy_must_match_the_verified_bundle_before_git_reads_it(self):
        copy = saved_products.copy_file

        def changed(directory, name, target, size):
            copy(directory, name, target, size)
            target.write_bytes(b'changed')

        with patch.object(saved_products, 'copy_file', changed), patch.object(study_sources, '_checkout') as checkout:
            with self.assertRaises(v1.Error):
                self.restore()
            checkout.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_concurrent_destination_claim_is_never_replaced(self):
        checkout = study_sources.checkout_backup

        def claim(*args):
            result = checkout(*args)
            self.target.mkdir()
            (self.target / 'keep').write_bytes(b'mine')
            return result

        with patch.object(study_sources, 'checkout_backup', claim), self.assertRaises(v1.Error):
            self.restore()
        self.assertEqual([p.name for p in self.target.iterdir()], ['keep'])
        self.assertEqual((self.target / 'keep').read_bytes(), b'mine')
