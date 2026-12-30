"""Relocate an idle database copy without opening the project or changing trainer history."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_continuation import TRAINER
from tuldok_log import checkpoints
from tuldok_project import builds, plan, store, v1


class Relocation(BuildCase):
    def copy(self, *, interrupted=False):
        if interrupted:
            (self.code / 'train.py').write_text(TRAINER)
            self.commit('Save two checkpoints.')
        self.assertEqual(self.build('recipes/fit-a')['ok'], not interrupted)
        self.before = self.runs()
        self.destination = self.temporary / 'new home'
        shutil.copytree(self.home, self.destination)
        self.enterContext(patch.dict(os.environ, TULDOK_PROJECT_HOME=str(self.destination)))
        self.fit = next(r for r in self.before if r['reference'] == 'recipes/fit-a')
        self.new = self.destination / self.project_id / 'runs'
        self.output = self.new / self.fit['id'] / 'output'

    def cli(self, *args):
        return subprocess.run([sys.executable, '-m', 'tuldok_project', 'relocate-runs', self.folder, *args],
                              capture_output=True, text=True, timeout=30)

    def test_preview_then_change_only_locations(self):
        self.copy()
        self.home.rename(self.temporary / 'detached')
        preview = self.cli('--json')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        report = json.loads(preview.stdout)
        self.assertEqual(report, v1.relocate_runs(self.folder))
        self.assertEqual((report['runs'], report['products'], report['applied']), (2, 2, False))
        self.assertEqual(self.runs(), self.before)
        self.assertIn(report['review'], self.cli().stdout)
        done = self.cli('--apply', report['review'], '--json')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), dict(report, applied=True))
        for old, new in zip(self.before, self.runs(), strict=True):
            self.assertEqual(new, dict(old, directory=str(self.new / old['id'])))
        self.assertEqual(self.plan('recipes/fit-a')['counts']['build'], 0)
        self.assertNotEqual(self.cli('--apply', report['review']).returncode, 0)

    def test_interrupted_copy_can_continue_without_the_original(self):
        self.copy(interrupted=True)
        self.home.rename(self.temporary / 'detached')
        report = v1.relocate_runs(self.folder)
        self.assertEqual(report['checkpoints'], 2)
        v1.relocate_runs(self.folder, apply=report['review'])
        item = checkpoints.inspect_checkpoint(self.output, 2)
        choice = dict(step=2, run=self.fit['id'], identity=item.identity)
        with self.opened() as project:
            made = plan.review(project, targets=['recipes/fit-a'], continuation=choice)
        done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertTrue(done['ok'], done)
        with self.opened() as project:
            child = builds.run_details(project, done['steps'][0]['run_id'])
        self.assertEqual(child['restoration']['status'], 'confirmed')
        self.assertEqual(child['continuation'], choice)

    def test_missing_save_selected_by_a_child_is_not_just_a_shorter_list(self):
        self.copy(interrupted=True)
        item = checkpoints.inspect_checkpoint(self.output, 2)
        choice = dict(step=2, run=self.fit['id'], identity=item.identity)
        with self.opened() as project:
            made = plan.review(project, targets=['recipes/fit-a'], continuation=choice)
        self.assertTrue(builds.execute(self.folder, made, confirm=lambda _: True)['ok'])
        self.assertEqual(v1.relocate_runs(self.folder)['checkpoints'], 2)
        (self.output / item.path).parent.rename(self.temporary / 'omitted')
        with self.assertRaisesRegex(v1.Error, 'parent checkpoint'):
            v1.relocate_runs(self.folder)

    def test_cannot_reuse_review_for_other_bytes_or_a_damaged_checkpoint(self):
        self.copy(interrupted=True)
        token = v1.relocate_runs(self.folder)['review']
        (self.output.parent / 'stderr.log').write_bytes(b'changed')
        with self.assertRaises(v1.Error) as error:
            v1.relocate_runs(self.folder, apply=token)
        self.assertEqual(error.exception.code, 'stale')
        payload = self.output / checkpoints.inspect_checkpoint(self.output, 4).path
        payload.write_bytes(b'X')
        with self.assertRaises(v1.Error):
            v1.relocate_runs(self.folder)
        self.assertEqual(self.runs(), self.before)

    def test_unreadable_checkpoint_names_the_step_without_repeating_manifest_data(self):
        self.copy(interrupted=True)
        slot = (self.output / checkpoints.inspect_checkpoint(self.output, 4).path).parent
        original, = slot.glob('*.json')
        fields = json.loads(original.read_bytes())
        original.unlink()
        for version, hint in [('future-private-format', 'unsupported'), ('tuldok_checkpoint_work_v1', 'verify')]:
            with self.subTest(version=version):
                raw = json.dumps(dict(fields, format=version, window={'private-label': 1})).encode()
                manifest = slot / (hashlib.sha256(raw).hexdigest() + '.json')
                manifest.write_bytes(raw)
                result = self.cli()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(self.fit['id'], result.stderr)
                self.assertIn('checkpoint at step 4', result.stderr)
                self.assertIn(hint, result.stderr.lower())
                self.assertIn('Tuldok version', result.stderr)
                self.assertNotIn('private', result.stderr)
                self.assertEqual(self.runs(), self.before)
                manifest.unlink()

    def test_missing_linked_or_damaged_product(self):
        self.copy()
        output = self.output.rename(self.temporary / 'away')
        with self.assertRaises(v1.Error):
            v1.relocate_runs(self.folder)
        self.output.symlink_to(output)
        with self.assertRaises(v1.Error):
            v1.relocate_runs(self.folder)
        self.output.unlink()
        output.rename(self.output)
        (self.output / 'weights.json').write_bytes(b'changed')
        with self.assertRaises(v1.Error):
            v1.relocate_runs(self.folder)
        self.assertEqual(self.runs(), self.before)

    def test_active_work_and_changed_database(self):
        self.copy()
        report = v1.relocate_runs(self.folder)
        with self.opened() as project:
            with self.assertRaises(v1.Error) as error:
                v1.relocate_runs(self.folder)
            self.assertEqual(error.exception.code, 'busy')
            project._execute("UPDATE {schema}.runs SET state = 'running' WHERE id = %s", (self.fit['id'],))
        with self.assertRaises(v1.Error) as error:
            v1.relocate_runs(self.folder)
        self.assertEqual(error.exception.code, 'busy')
        with self.opened() as project:
            project._execute("UPDATE {schema}.runs SET state = 'succeeded' WHERE id = %s", (self.fit['id'],))
            project._execute('UPDATE {schema}.products SET current = false')
        with self.assertRaises(v1.Error) as error:
            v1.relocate_runs(self.folder, apply=report['review'])
        self.assertEqual(error.exception.code, 'stale')

    def test_pending_approval_blocks_a_previously_reviewed_relocation(self):
        self.copy()
        preview = v1.relocate_runs(self.folder)
        with v1.Project(self.folder, request=True) as client:
            request = client.submit(client.plan('recipes/fit-b'), key='a' * 32)
            self.assertEqual(request['state'], 'awaiting-approval')
        with self.assertRaises(v1.Error) as error:
            v1.relocate_runs(self.folder, apply=preview['review'])
        self.assertEqual(error.exception.code, 'busy')
        self.assertEqual(self.runs(), self.before)

    def test_review_is_for_one_destination(self):
        self.copy()
        preview = v1.relocate_runs(self.folder)
        other = self.temporary / 'second'
        shutil.copytree(self.destination, other)
        with patch.dict(os.environ, TULDOK_PROJECT_HOME=str(other)):
            with self.assertRaises(v1.Error) as error:
                v1.relocate_runs(self.folder, apply=preview['review'])
            self.assertEqual(error.exception.code, 'stale')
        self.assertEqual(self.runs(), self.before)

    def test_rollback_before_product_update(self):
        self.copy()
        report = v1.relocate_runs(self.folder)
        execute = store.Project._execute

        def fail(project, query, *args):
            if 'UPDATE {schema}.products' in query:
                raise RuntimeError('interrupted')
            return execute(project, query, *args)

        with patch.object(store.Project, '_execute', fail), self.assertRaisesRegex(RuntimeError, 'interrupted'):
            v1.relocate_runs(self.folder, apply=report['review'])
        self.assertEqual(self.runs(), self.before)
        self.assertEqual(v1.relocate_runs(self.folder), report)
