"""Private project backups retain committed code and all attempts, including failed fits."""
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_continuation import TRAINER
from tuldok_project import v1


class Backup(BuildCase):
    def setUp(self):
        super().setUp()
        self.target = self.temporary / 'private backup'

    def cli(self, *args):
        return subprocess.run([sys.executable, '-m', 'tuldok_project', *args],
                              capture_output=True, text=True, timeout=60)

    def test_library_requires_consent_and_keeps_the_exact_curated_map(self):
        from tuldok_project import research_collection

        source = self.temporary / 'research.map.json'
        research_collection.refresh(source, [self.root], branches=True)
        data = json.loads(source.read_bytes())
        entry, = data['studies']
        entry.update(title='Edited title', report='external.html')
        data['studies'].append(dict(id='earlier', title='Pattern', models=[], links={}))
        entry['links']['earlier'] = ['Branched from pattern study']
        source.write_text(json.dumps(data, indent=4))
        identity = entry["project"], entry["revision"]
        v1.review_study(source, *identity, exclude="Swapped controls")
        ordinary = self.temporary / 'ordinary'
        self.assertNotIn('library', v1.backup_project(self.folder, ordinary))
        hidden = ordinary / 'payload/research.map.json'
        self.assertFalse(hidden.exists())
        hidden.write_bytes(source.read_bytes())
        with self.assertRaises(v1.Error):
            v1.verify_backup(ordinary)
        done = self.cli('backup-project', self.folder, self.target, '--include-library', source, '--json')
        self.assertEqual(done.returncode, 0, done.stderr)
        report = json.loads(done.stdout)
        self.assertEqual(report['library']['studies'], 2)
        saved = self.target / 'payload/research.map.json'
        self.assertEqual(saved.read_bytes(), source.read_bytes())
        self.assertEqual(v1.review_study(saved, *identity)["status"], "excluded")
        self.assertFalse((saved.parent / 'external.html').exists())
        source.unlink()
        with patch.dict(os.environ, TULDOK_DATABASE_URL='invalid'):
            self.assertEqual(v1.verify_backup(self.target, expect=report['sha256']), report)
            checked = self.cli('verify-backup', self.target)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertIn('payload/research.map.json', checked.stdout)
        saved.write_bytes(saved.read_bytes().replace(b'Edited', b'Hidden'))
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target)
        saved.unlink()
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target)

    def test_unrelated_stale_invalid_or_linked_library_fails_before_dump(self):
        from tuldok_project import research_collection

        source = self.temporary / 'library.json'
        research_collection.refresh(source, [self.root], branches=True)
        data = json.loads(source.read_bytes())
        entry, = data['studies']
        link = self.temporary / 'link.json'
        link.symlink_to(source)
        with patch('tuldok_project.project_backup._dump') as dump:
            with self.assertRaises(v1.Error):
                v1.backup_project(self.folder, self.target, library=link)
            for raw in (json.dumps(dict(data, studies=[dict(entry, project='f'*32)])),
                        json.dumps(dict(data, studies=[dict(entry, revision='0'*40)])), '{}', 'x' * (8 << 20) + 'x'):
                source.write_text(raw)
                with self.assertRaises(v1.Error):
                    v1.backup_project(self.folder, self.target, library=source)
                self.assertFalse(self.target.exists())
            dump.assert_not_called()

    def test_verify_includes_completed_product_checkpoints_without_changing_the_receipt(self):
        from tuldok_log import checkpoints

        code = TRAINER.split('    sys.exit(8)')[0] + "    (out / 'weights.json').write_text('1')\n"
        (self.code / 'train.py').write_text(code)
        self.commit('Publish two intermediate saves in a completed product.')
        self.assertTrue(self.build('recipes/fit-a')['ok'])
        receipt = v1.backup_project(self.folder, self.target)
        self.assertEqual(receipt['checkpoints'], 0)
        run = self.runs('recipes/fit-a')[0]['id']
        folder = self.target / 'payload/products' / self.project_id / 'runs' / run / 'output'
        expected = [dict(run=run, step=item.step, identity=item.identity, bytes=item.size, sha256=item.sha256)
                    for item in checkpoints.discover(folder)]
        self.assertEqual([r['step'] for r in expected], [2, 4])
        with patch.dict(os.environ, TULDOK_DATABASE_URL='invalid'), patch.object(
                checkpoints, 'open_checkpoint', side_effect=AssertionError('Do not read state twice')):
            inventory = v1.verify_backup(self.target, expect=receipt['sha256'], checkpoints=True)
            cli = self.cli('verify-backup', self.target, '--checkpoints', '--json')
        self.assertEqual(inventory, dict(backup=receipt, output_checkpoints=expected))
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), inventory)
        self.assertEqual(v1.verify_backup(self.target), receipt)
        text = self.cli('verify-backup', self.target, '--checkpoints')
        self.assertIn('2 published checkpoints', text.stdout)
        self.assertIn(run, text.stdout)
        self.assertIn(expected[0]['identity'], text.stdout)
        library = self.temporary / 'library.json'
        from tuldok_project import research_collection
        research_collection.refresh(library, [self.root], branches=True)
        result = self.cli('map-backups', library, '--backup', self.target, receipt['sha256'], '--checkpoints')
        self.assertEqual(result.returncode, 0, result.stderr)
        entry, = json.loads(library.read_bytes())['studies']
        self.assertEqual(entry['publishedCheckpoints'], {receipt['sha256']: 2})
        self.assertEqual(entry['projectBackups'][0]['checkpoints'], 0)

    def test_inventory_refuses_a_valid_backup_with_a_damaged_product_save(self):
        code = TRAINER.split('    sys.exit(8)')[0] + """
    item = checkpoints.inspect_checkpoint(out, 2)
    (out / item.path).write_bytes(b'x')
    (out / 'weights.json').write_text('1')
"""
        (self.code / 'train.py').write_text(code)
        self.commit('The product file matches the run but the save has changed.')
        self.assertTrue(self.build('recipes/fit-a')['ok'])
        receipt = v1.backup_project(self.folder, self.target)
        self.assertEqual(receipt, v1.verify_backup(self.target))
        with self.assertRaisesRegex(v1.Error, 'checkpoint'):
            v1.verify_backup(self.target, checkpoints=True)
        library = self.temporary / 'library.json'
        from tuldok_project import research_collection
        research_collection.refresh(library, [self.root], branches=True)
        original = library.read_bytes()
        result = self.cli('map-backups', library, '--backup', self.target, receipt['sha256'], '--checkpoints')
        self.assertEqual(result.returncode, 1)
        self.assertIn('checkpoint', result.stderr)
        self.assertEqual(library.read_bytes(), original)

    def test_interrupted_branch_and_offline_verification(self):
        self.git('checkout', '-b', 'fit')
        (self.code / 'train.py').write_text(TRAINER)
        self.commit('Save a pair of checkpoints.')
        self.assertFalse(self.build('recipes/fit-a')['ok'])
        before = self.runs()
        self.git('checkout', '-')
        done = self.cli('backup-project', self.folder, self.target, '--json')
        self.assertEqual(done.returncode, 0, done.stderr)
        report = json.loads(done.stdout)
        self.assertEqual((report['runs'], report['products'], report['checkpoints']), (2, 1, 2))
        inventory = v1.verify_backup(self.target, expect=report["sha256"], checkpoints=True)
        self.assertEqual(inventory["backup"], report)
        self.assertEqual([row["step"] for row in inventory["output_checkpoints"]], [2, 4])
        self.assertEqual(self.target.stat().st_mode & 0o077, 0)
        self.assertEqual(before, self.runs())
        data = self.target / 'payload'
        self.assertTrue((data / 'history.dump').is_file())
        root = data / 'products' / self.project_id / 'runs'
        self.assertEqual(sorted(os.listdir(root)), sorted(row['id'] for row in before))
        self.home.rename(self.temporary / 'offline')
        self.root.rename(self.temporary / 'hidden')
        with patch.dict(os.environ, TULDOK_DATABASE_URL='invalid'):
            check = self.cli('verify-backup', self.target, '--expect', report['sha256'], '--json')
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertEqual(json.loads(check.stdout), report)
        copy = self.temporary / 'copy'
        subprocess.run(['git', 'clone', '--quiet', data / 'project.bundle', copy], check=True)
        subprocess.run(['git', '-C', copy, 'rev-parse', '--verify', 'origin/fit'], check=True, capture_output=True)
        state, = root.glob('*/output/checkpoints-v1/step-4/state')
        state.write_bytes(b'X')
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target)

    def test_deleted_checkpoint_required_by_a_continuation(self):
        from tuldok_log import checkpoints
        from tuldok_project import builds, plan

        (self.code / 'train.py').write_text(TRAINER)
        self.commit('Interrupt before continuation.')
        self.assertFalse(self.build('recipes/fit-a')['ok'])
        parent, = self.runs('recipes/fit-a')
        out = Path(parent['directory']) / 'output'
        item = checkpoints.inspect_checkpoint(out, 2)
        choice = dict(step=2, run=parent['id'], identity=item.identity)
        with self.opened() as project:
            made = plan.review(project, targets=['recipes/fit-a'], continuation=choice)
        self.assertTrue(builds.execute(self.folder, made, confirm=lambda _: True)['ok'])
        (out / item.path).parent.rename(self.temporary / 'lost')
        with self.assertRaisesRegex(v1.Error, 'parent checkpoint'):
            v1.backup_project(self.folder, self.target)
        self.assertFalse((self.target / 'backup.json').exists())

    def test_no_overwrite_or_overlap(self):
        self.build('datasets/numbers')
        self.target.mkdir()
        (self.target / 'mine').write_text('research')
        for target in (self.target, self.root / 'backup', self.home / 'backup'):
            with self.assertRaises(v1.Error):
                v1.backup_project(self.folder, target)
        self.assertEqual((self.target / 'mine').read_text(), 'research')
        self.assertEqual(os.listdir(self.target), ['mine'])

    def test_dirty_checkout_or_active_run(self):
        self.build('datasets/numbers')
        path = self.root / 'new.txt'
        path.write_text('uncommitted')
        with self.assertRaises(v1.Error):
            v1.backup_project(self.folder, self.target)
        path.unlink()
        with self.opened() as project:
            project._execute("UPDATE {schema}.runs SET state = 'running'")
        with self.assertRaises(v1.Error):
            v1.backup_project(self.folder, self.target)
        self.assertFalse(self.target.exists())

    def test_missing_project_store_remains_absent(self):
        import uuid
        from tuldok_project import store

        path = self.folder / 'tuldok.json'
        document = json.loads(path.read_bytes())
        document['id'] = uuid.uuid4().hex
        path.write_text(json.dumps(document))
        self.commit('Start a separate project.')
        with self.assertRaisesRegex(v1.Error, 'bound'):
            v1.backup_project(self.folder, self.target)
        with store.lock_project(document['id'], None) as project:
            self.assertFalse(project._schema_exists())
        self.assertFalse(self.target.exists())

    def test_database_failure_does_not_print_a_password_or_publish_a_receipt(self):
        import psycopg
        self.build('datasets/numbers')
        original = subprocess.run

        def fail(args, **options):
            if args[0] != 'pg_dump':
                return original(args, **options)
            self.assertNotIn('private-token', str(args))
            self.assertEqual(options['env']['PGPASSWORD'], 'private-token')
            raise subprocess.CalledProcessError(1, args, stderr=b'private-token')

        with (patch.object(psycopg.ConnectionInfo, 'password', 'private-token'),
              patch.object(subprocess, 'run', fail), self.assertRaises(v1.Error) as failure):
            v1.backup_project(self.folder, self.target)
        self.assertNotIn('private-token', str(failure.exception))
        self.assertFalse((self.target / 'backup.json').exists())

    def test_partial_backup_cannot_verify(self):
        self.build('datasets/numbers')
        with patch('tuldok_project.saved_products.copy_file', side_effect=OSError('full')):
            with self.assertRaises(v1.Error):
                v1.backup_project(self.folder, self.target)
        self.assertFalse((self.target / 'backup.json').exists())
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target)

    def test_verify_rejects_missing_surplus_and_linked_files_and_changed_receipt(self):
        self.build('datasets/numbers')
        report = v1.backup_project(self.folder, self.target)
        self.assertEqual(v1.verify_backup(self.target, expect=report['sha256']), report)
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target, expect='a' * 64)
        payload = self.target / 'payload'
        extra = payload / 'extra'
        extra.touch()
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target)
        extra.unlink()
        path = payload / 'history.dump'
        moved = path.rename(self.temporary / 'external')
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target)
        path.symlink_to(moved)
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target)
        path.unlink()
        moved.rename(path)
        receipt = self.target / 'backup.json'
        receipt.write_text(json.dumps(dict(json.loads(receipt.read_bytes()), runs=0)))
        with self.assertRaises(v1.Error):
            v1.verify_backup(self.target)

    def test_already_damaged_product_or_link_is_not_backed_up(self):
        self.build('recipes/fit-a')
        run, = self.runs('recipes/fit-a')
        path = Path(run['directory']) / 'output' / 'weights.json'
        original = path.read_bytes()
        path.write_bytes(b'x' * len(original))
        with self.assertRaises(v1.Error):
            v1.backup_project(self.folder, self.target)
        path.write_bytes(original)
        (path.parent.parent / 'outside').symlink_to(self.temporary)
        with self.assertRaises(v1.Error):
            v1.backup_project(self.folder, self.temporary / 'second')
