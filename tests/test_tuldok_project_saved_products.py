"""Run products survive moving the copy and removing the run store."""
import errno
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_adoption import AdoptionCase
from test_tuldok_project_cli import run
from tuldok_project import folder, integrity, saved_products


class SaveFromProject(AdoptionCase):
    def test_scratch_run_and_adopted_input_remain_labelled(self):
        self.adopt(self.numbers_entry())
        self.assertTrue(self.build('recipes/fit-a', scratch=True)['ok'])
        target = self.temporary / 'outputs'
        result = run('products', self.folder, '--save-to', target)
        self.assertEqual(result.returncode, 0, result.stderr)
        dataset, fit = saved_products.verify(target)['products']
        self.assertTrue(dataset['adopted'])
        self.assertEqual(dataset['commit'], '')
        self.assertTrue(fit['scratch'])
        self.assertFalse(self.numbers.samefile(target / dataset['run_id'] / 'numbers.json'))

    def test_all_products_selected_once_and_verified_without_originals(self):
        self.assertTrue(self.build('benchmarks/score')['ok'])
        before = self.runs()
        source = self.products()
        target = self.temporary / 'saved'
        result = run('products', self.folder, '--json', '--save-to', target)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = json.loads(result.stdout)
        self.assertEqual(saved['project_id'], self.project_id)
        self.assertNotIn(str(self.temporary), result.stdout)
        self.assertEqual(target.stat().st_mode & 0o077, 0)
        self.assertEqual([r['run_id'] for r in saved['products']], [r['run_id'] for r in source])
        self.assertEqual(self.runs(), before)
        for item in source:
            self.assertNotIn('content_sha256', item)
            root = Path(item['directory'])
            for path in root.rglob('*'):
                if path.is_file():
                    copy = target / item['run_id'] / path.relative_to(root)
                    self.assertEqual(copy.read_bytes(), path.read_bytes())
                    self.assertFalse(copy.samefile(path))
        result = run('products', self.folder, 'score', '--save-to', self.temporary / 'scores', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r['subject'] for r in json.loads(result.stdout)['products']], ['fit-a', 'zero'])
        moved = target.rename(self.temporary / 'moved')
        self.home.rename(self.temporary / 'unavailable')
        try:
            result = run('verify-products', moved, '--json', database=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), saved)
        finally:
            (self.temporary / 'unavailable').rename(self.home)

    def test_empty_destination_overlap_and_same_size_damage(self):
        target = self.temporary / 'saved'
        empty = run('products', self.folder, '--save-to', target)
        self.assertEqual(empty.returncode, 1)
        self.assertIn('No current products', empty.stderr)
        self.assertFalse(target.exists())
        self.assertTrue(self.build('datasets/numbers')['ok'])
        alias = self.temporary / 'alias'
        alias.symlink_to(self.code)
        for parent in (self.home, self.folder, alias):
            result = run('products', self.folder, '--save-to', parent / 'copy')
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertFalse((parent / 'copy').exists())
        path = Path(self.products()[0]['directory']) / 'numbers.json'
        path.write_bytes(b'x' * path.stat().st_size)
        result = run('products', self.folder, '--save-to', target, '--json')
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('differs from run', result.stderr)
        self.assertFalse((target / 'products.json').exists())


class OfflineCopy(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.source, self.target = base / 'source', base / 'saved'
        self.project = base / 'project'
        self.project.mkdir()
        (self.source / '.checkpoints' / 'empty').mkdir(parents=True)
        self.state = self.source / '.checkpoints' / 'state'
        self.state.write_bytes(b's' * (integrity.CHUNK + 7))
        self.row = dict(run_id='1' * 32, reference='recipes/train', subject='', scratch=True, adopted=False,
                        directory=str(self.source), commit='', content_sha256=integrity.tree_digest(self.source))
        self.output = self.target / self.row['run_id']
        self.manifest = self.target / 'products.json'

    def save(self):
        return saved_products.save(self.target, self.project, '2' * 32, self.project, [self.row])

    def test_checkpoint_independence_and_no_overwrite(self):
        saved = self.save()
        self.state.write_bytes(b'changed')
        self.assertEqual(saved_products.verify(self.target), saved)
        with self.assertRaises(FileExistsError):
            self.save()
        (self.output / '.checkpoints' / 'empty').rmdir()
        result = run('verify-products', self.target, '--json', database=False)
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('differs from run', result.stderr)

    def test_interrupted_save_has_no_completion_record(self):
        with patch.object(os, 'link', side_effect=OSError(errno.ENOSPC, 'disk full')):
            with self.assertRaisesRegex(OSError, 'disk full'):
                self.save()
        self.assertFalse(self.manifest.exists())
        with self.assertRaises(folder.Missing):
            saved_products.verify(self.target)

    def test_cannot_copy_links_or_pipes(self):
        bad = self.source / 'bad'
        for index, make in enumerate((lambda: bad.symlink_to(self.project), lambda: os.mkfifo(bad))):
            make()
            with self.assertRaisesRegex(OSError, 'link or special'):
                self.save()
            self.assertFalse(self.manifest.exists())
            self.target.rename(bad.parent.parent / ('refused-' + str(index)))
            bad.unlink()

    def test_bad_inventory_cannot_redirect_checks(self):
        saved = self.save()
        for changed in (dict(run_id='../source'), dict(content_sha256=''), dict(adopted=1)):
            data = dict(saved, products=[dict(saved['products'][0], **changed)])
            self.manifest.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                saved_products.verify(self.target)
        self.manifest.unlink()
        self.manifest.symlink_to(self.state)
        with self.assertRaises(folder.Unsafe):
            saved_products.verify(self.target)
