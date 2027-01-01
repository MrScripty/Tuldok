"""A cold recovery must not depend on a surviving checkout, database or previous storage."""
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_continuation import TRAINER
from tuldok_log import checkpoints
from tuldok_project import builds, plan, store, v1


class Recover(BuildCase):
    def setUp(self):
        super().setUp()
        self.archive = self.temporary / 'trusted backup'
        self.destination = self.temporary / "researcher's checkout"
        self.space = self.temporary / 'new home'

    def save(self, *, detach=True):
        report = v1.backup_project(self.folder, self.archive)
        self.digest = report['sha256']
        if detach:
            store.drop_project(self.project_id)
            self.root.rename(self.temporary / 'offline')
            self.home.mkdir(exist_ok=True)
            self.home.rename(self.temporary / 'absent')
        self.enterContext(patch.dict(os.environ, TULDOK_PROJECT_HOME=str(self.space)))

    def restore(self):
        return v1.recover_project(self.archive, self.destination, expect=self.digest)

    def absent(self):
        self.assertFalse(self.destination.exists())
        self.assertFalse((self.space / self.project_id).exists())
        with store.lock_project(self.project_id, None) as db:
            self.assertFalse(db._schema_exists())
            self.assertFalse(db._execute(
                'SELECT 1 FROM pg_namespace WHERE nspname LIKE %s',
                ('recover_' + self.project_id + '%',)).fetchone())

    def test_recovery_connection_failure_before_import_is_actionable_and_private(self):
        self.save()
        dsn = 'host=/missing-private-socket port=55411 dbname=private_test user=private_user'
        with self.assertRaises(v1.Error) as caught:
            v1.recover_project(self.archive, self.destination, expect=self.digest, dsn=dsn)
        self.assertEqual(caught.exception.code, 'unavailable')
        result = subprocess.run([sys.executable, '-m', 'tuldok_project', 'recover-project', self.archive,
                                 self.destination, '--expect', self.digest, '--json'],
                                env=dict(os.environ, TULDOK_DATABASE_URL=dsn),
                                capture_output=True, text=True, timeout=90)
        self.assertNotEqual(result.returncode, 0)
        for message in (str(caught.exception), result.stderr + result.stdout):
            self.assertIn('PostgreSQL', message)
            self.assertIn('port', message)
            self.assertNotIn('private', message)
            self.assertNotIn('55411', message)
            self.assertNotIn('free space', message)
        self.absent()
        self.assertEqual(self.restore()['backup'], self.digest)

    def test_database_error_after_lock_keeps_import_guidance(self):
        import psycopg
        self.save()
        with patch.object(store.Project, '_schema_exists', side_effect=psycopg.OperationalError('private diagnostic')):
            with self.assertRaises(v1.Error) as caught:
                self.restore()
        self.assertEqual(caught.exception.code, 'unavailable')
        self.assertIn('available space', str(caught.exception))
        self.assertNotIn('private diagnostic', str(caught.exception))
        self.absent()

    def test_next_edit_advances_only_the_original_active_branch(self):
        self.git('branch', '-M', 'study')
        self.git('checkout', '-qb', 'trial/評価')
        self.save()
        report = self.restore()
        self.assertEqual(report['branch'], 'trial/評価')
        git = ['git', '-C', self.destination]
        subprocess.run([*git, '-c', 'user.name=New work', '-c', 'user.email=research@example.invalid',
                        'commit', '-qm', 'Next experiment', '--allow-empty'], check=True)
        for ref, expected in [('study', report['revision']), ('trial/評価', 'HEAD')]:
            tips = subprocess.check_output([*git, 'rev-parse', ref, expected]).splitlines()
            self.assertEqual(tips[0], tips[1])

    def test_detached_checkout_does_not_move_a_matching_branch(self):
        self.git('branch', '-M', 'study')
        self.git('checkout', '--detach', 'HEAD')
        self.save()
        self.assertIsNone(self.restore()['branch'])
        self.assertEqual(subprocess.check_output(['git', '-C', self.destination, 'branch', '--show-current']), b'')

    def test_detached_commit_without_any_matching_branch_is_recoverable(self):
        self.git('branch', '-M', 'study')
        self.git('checkout', '--detach', 'HEAD')
        self.commit_after_edit()
        self.save()
        receipt = self.restore()
        self.assertIsNone(receipt['branch'])
        git = ['git', '-C', self.destination]
        self.assertEqual(subprocess.check_output([*git, 'rev-parse', 'HEAD']).decode().strip(), receipt['revision'])
        self.assertEqual(subprocess.check_output([*git, 'for-each-ref', '--format=%(refname)', 'refs/heads/']),
                         b'refs/heads/study\n')

    def change_receipt(self, branch):
        from tuldok_project import project_backup
        path = self.archive / 'backup.json'
        report = json.loads(path.read_bytes())
        report.pop('sha256')
        if branch == '':
            report.pop('branch', None)
        else:
            report['branch'] = branch
        sealed = project_backup._seal(report)
        self.digest = sealed['sha256']
        path.write_text(json.dumps(sealed))

    def test_older_backup_retains_revision_selection(self):
        self.git('branch', '-M', 'study')
        self.save()
        self.change_receipt('')
        report = self.restore()
        self.assertEqual(report['branch'], 'study')
        self.assertIn('branch', report['warnings'][-1])

    def test_wrong_branch_tip_refused_before_database_import(self):
        self.git('branch', 'older')
        self.commit_after_edit()
        self.save()
        self.change_receipt('older')
        with patch('tuldok_project.recover_project._import_history') as load:
            with self.assertRaisesRegex(v1.Error, 'branch'):
                self.restore()
            load.assert_not_called()
        self.absent()

    def commit_after_edit(self):
        (self.code / 'note.txt').write_text('Experiment')
        self.commit('Change the experiment.')

    def test_no_receipt_after_same_tip_switch_during_backup(self):
        from tuldok_project import project_backup
        self.git('branch', 'alternate')
        original = project_backup._bundle

        def switch(*args, **kwargs):
            original(*args, **kwargs)
            self.git('checkout', '-q', 'alternate')

        with patch.object(project_backup, '_bundle', side_effect=switch):
            with self.assertRaisesRegex(v1.Error, 'changed'):
                self.save(detach=False)
        self.assertFalse((self.archive / 'backup.json').exists())

    def test_cli_branch_checkpoint_and_new_work(self):
        self.git('branch', '-M', 'main')
        self.git('checkout', '-qb', 'fit')
        (self.code / 'train.py').write_text(TRAINER)
        self.commit('Save two checkpoints on a side branch.')
        self.assertFalse(self.build('recipes/fit-a')['ok'])
        original, = self.runs('recipes/fit-a')
        self.git('checkout', 'main')
        self.save()
        result = subprocess.run([sys.executable, '-m', 'tuldok_project', 'recover-project', self.archive,
                                 self.destination, '--expect', self.digest, '--json'],
                                capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt['branch'], 'main')
        self.assertEqual(receipt['backup'], self.digest)
        self.assertEqual((receipt['runs'], receipt['products'], receipt['checkpoints']), (2, 1, 2))
        folder = self.destination / 'project'
        self.assertEqual(Path(receipt['folder']), folder)
        self.assertEqual(Path(receipt['home']), self.space)
        self.assertEqual(self.destination.stat().st_mode & 0o077, 0)
        self.assertEqual(v1.backup_project(folder, self.temporary / 'second')['checkpoints'], 2)
        subprocess.run(['git', '-C', self.destination, 'switch', '-q', 'fit'], check=True)
        with store.open_project(folder) as db:
            parent, = builds.runs(db, 'recipes/fit-a')
            self.assertEqual(parent['id'], original['id'])
            output = self.space / self.project_id / 'runs' / original['id'] / 'output'
            self.assertEqual(Path(parent['directory']), output.parent)
            saved = checkpoints.inspect_checkpoint(output, 4)
            selection = dict(step=4, run=parent['id'], identity=saved.identity)
            made = plan.review(db, targets=['recipes/fit-a'], continuation=selection)
        self.assertTrue(builds.execute(folder, made, confirm=lambda _: True)['ok'])
        with store.open_project(folder) as db:
            child, = [r for r in builds.runs(db, 'recipes/fit-a') if r['id'] != original['id']]
            self.assertEqual((Path(child['directory']) / 'output/weights.json').read_text(), '4')
        v1.verify_backup(self.archive, expect=self.digest)

    def test_empty_project(self):
        self.save()
        self.assertEqual(self.restore()['runs'], 0)
        with store.open_project(self.destination / 'project') as db:
            self.assertEqual(builds.runs(db), [])

    def test_original_database_wins(self):
        self.build('datasets/numbers')
        before = self.runs()
        self.save(detach=False)
        with self.assertRaisesRegex(v1.Error, 'already'):
            self.restore()
        self.assertEqual(self.runs(), before)
        self.assertFalse(self.destination.exists())

    def test_existing_directories(self):
        self.save()
        for path in (self.destination, self.space / self.project_id):
            path.mkdir(parents=True)
            with self.assertRaises(v1.Error):
                self.restore()
            self.assertFalse(list(path.iterdir()))
            path.rmdir()
            self.absent()

    def test_receipt_required_and_copy_verified_before_import(self):
        self.save()
        for digest in (None, '', '1' * 64):
            with self.assertRaises(v1.Error):
                v1.recover_project(self.archive, self.destination, expect=digest)
            self.absent()
        dump = self.archive / 'payload/history.dump'
        with dump.open('r+b') as f:
            f.write(b'!')  # same size
        with self.assertRaises(v1.Error):
            self.restore()
        self.absent()

    def test_tool_failure_redacts_and_allows_retry(self):
        self.save()
        for tool in ('psql', 'pg_restore'):
            original = subprocess.run

            def fail(command, **options):
                if command[0] == tool:
                    raise FileNotFoundError('secret password')
                return original(command, **options)

            with patch.object(subprocess, 'run', fail), self.assertRaises(v1.Error) as caught:
                self.restore()
            self.assertNotIn('secret password', str(caught.exception))
            self.assertIn(tool, str(caught.exception))
            self.absent()
        self.assertEqual(self.restore()['runs'], 0)

    def test_failed_validation_rolls_back_rebinding(self):
        self.build('datasets/numbers')
        self.save()
        with patch('tuldok_project.relocate._check_copy', side_effect=v1.Error('damaged', 'stale')):
            with self.assertRaisesRegex(v1.Error, 'damaged'):
                self.restore()
        self.absent()
        self.assertEqual(self.restore()['products'], 1)

    def test_partial_sql_import_never_exposes_a_project(self):
        self.save()
        original = subprocess.run

        def interrupt(command, **options):
            result = original(command, **options)
            if command[0] == 'pg_restore':
                options['stdout'].write(b'\nSELECT 1 / 0;\n')
            return result

        with patch.object(subprocess, 'run', interrupt), self.assertRaisesRegex(v1.Error, 'psql'):
            self.restore()
        self.absent()
        self.assertEqual(self.restore()['runs'], 0)

    def test_storage_claimed_during_import(self):
        from tuldok_project import recover_project

        self.save()
        other = self.space / self.project_id
        load = recover_project._import_history

        def occupied(*args):
            load(*args)
            other.mkdir()
            (other / 'keep').write_text('new project')

        with patch.object(recover_project, '_import_history', occupied), self.assertRaises(v1.Error):
            self.restore()
        self.assertEqual((other / 'keep').read_text(), 'new project')
        self.assertEqual(os.listdir(other), ['keep'])
        self.assertFalse(self.destination.exists())
        with store.lock_project(self.project_id, None) as db:
            self.assertFalse(db._schema_exists())

    def test_recovery_to_original_location_after_loss(self):
        self.build('datasets/numbers')
        self.save()
        with patch.dict(os.environ, TULDOK_PROJECT_HOME=str(self.home)):
            report = v1.recover_project(self.archive, self.root, expect=self.digest)
        self.assertEqual(report['runs'], 1)
        self.assertTrue(Path(self.runs()[0]['directory']).is_relative_to(self.home))
        self.assertTrue(Path(self.runs()[0]['directory']).exists())
