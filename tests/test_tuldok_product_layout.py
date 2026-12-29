"""Git omits empty directories. Retain strict output verification across a fresh checkout."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import integrity, saved_products, v1

FIT = 'a'*32
EMPTY = 'b'*32


class Layout(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.home = Path(work.name)
        self.source = self.home/'send'/'outputs'
        self.side = self.source.with_name('outputs.layout.json')
        self.target = self.home/'restored'
        self.fit = self.source/FIT
        (self.fit/'a'/'音 1').mkdir(parents=True)
        (self.fit/'a'/'empty').mkdir()
        (self.fit/'cache').mkdir()
        (self.fit/'empty.dat').touch()
        (self.fit/'weights').write_bytes(b'original')
        (self.source/EMPTY).mkdir()
        rows = [dict(reference='recipes/'+key[0], subject='', run_id=key, commit='c'*40, scratch=False,
                     adopted=False, content_sha256=integrity.tree_digest(self.source/key)) for key in (FIT, EMPTY)]
        self.inventory = dict(format=saved_products.FORMAT, project_id='d'*32, products=rows)
        self.manifest = self.source/'products.json'
        self.manifest.write_text(json.dumps(self.inventory, indent=3)+'\n')

    def test_git_round_trip_offline(self):
        written = run('verify-products', self.source, '--layout', '--json', database=False)
        self.assertEqual(written.returncode, 0, written.stderr)
        self.assertEqual(json.loads(written.stdout), self.inventory)
        self.assertEqual(self.side.stat().st_mode & 0o077, 0)
        layout = json.loads(self.side.read_bytes())
        self.assertEqual(layout['empty'], [FIT+'/a/empty', FIT+'/a/音 1', FIT+'/cache', EMPTY])
        self.assertNotIn(str(self.home), self.side.read_text())
        for args in (['init', '-q'], ['add', '-f', '.'], ['-c', 'user.name=Test', '-c', 'user.email=t@test.invalid',
                                                        'commit', '-qm', 'Send'], ['clone', '-q', '.', self.home/'clone']):
            subprocess.run(['git', *args], cwd=self.source.parent, check=True)
        clone = self.home/'clone/outputs'
        self.assertFalse((clone/EMPTY).exists())
        strict = run('verify-products', clone, database=False)
        self.assertEqual(strict.returncode, 1)
        self.assertIn('tu restore-products', strict.stderr)
        restored = run('restore-products', clone, '--save-to', self.target, '--json', database=False)
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(json.loads(restored.stdout), self.inventory)
        self.assertEqual(saved_products.verify(self.target), self.inventory)
        self.assertEqual((self.target/'products.json').read_bytes(), self.manifest.read_bytes())
        self.assertFalse((clone/EMPTY).exists())
        self.assertTrue((self.target/FIT/'a/音 1').is_dir())
        self.assertEqual((self.target/FIT/'empty.dat').stat().st_size, 0)

    def test_optional_layout_cannot_replace_paths_or_repair_content(self):
        self.assertEqual(v1.save_product_layout(self.source), self.inventory)
        with self.assertRaises(v1.Error):
            v1.save_product_layout(self.source)
        self.assertEqual(v1.restore_products(self.source, self.target), self.inventory)
        with self.assertRaises(v1.Error):
            v1.restore_products(self.source, self.target)
        with self.assertRaises(v1.Error):
            v1.restore_products(self.source, self.fit/'copy')
        for label in ('edited', 'missing', 'link', 'extra'):
            destination = self.home/label
            weight = self.fit/'weights'
            weight.unlink(missing_ok=True)
            if label == 'edited':
                weight.write_bytes(b'modified')
            if label == 'link':
                weight.symlink_to(self.target/FIT/'weights')
            if label == 'extra':
                weight.write_bytes(b'original')
                (self.fit/'extra').mkdir()
            with self.subTest(label=label), self.assertRaises(v1.Error):
                v1.restore_products(self.source, destination)
            self.assertFalse((destination/'products.json').exists())

    def test_missing_layout_directs_author_to_verified_original(self):
        result = run('restore-products', self.source, '--save-to', self.target, database=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn('--layout', result.stderr)
        self.assertFalse(self.target.exists())

    def test_sidecar_is_optional_for_existing_verifiers(self):
        self.assertIn('product_layout', v1.capabilities())
        shutil.rmtree(self.fit/'a')
        shutil.rmtree(self.fit/'cache')
        (self.source/EMPTY/'nonempty').write_text('data')
        for row in self.inventory['products']:
            row['content_sha256'] = integrity.tree_digest(self.source/row['run_id'])
        self.manifest.write_text(json.dumps(self.inventory))
        v1.save_product_layout(self.source)
        self.assertEqual(json.loads(self.side.read_bytes())['empty'], [])
        self.assertEqual(saved_products.verify(self.source), self.inventory)
        self.assertEqual(v1.restore_products(self.source, self.target), self.inventory)

    def test_untrusted_layout_and_inventory(self):
        v1.save_product_layout(self.source)
        data = json.loads(self.side.read_bytes())
        for i, paths in enumerate([[FIT+'/../../escape'], [str(self.home/'escape')], ['x/z'], [FIT+'/a//b'],
                                   [None], [FIT]*2, [FIT+'/cache']*50001, [FIT+'/.'], []]):
            self.side.write_text(json.dumps(dict(data, empty=paths)))
            with self.subTest(paths=i), self.assertRaises(v1.Error):
                v1.restore_products(self.source, self.home/str(i))
            self.assertFalse((self.home/str(i)/'products.json').exists())
            self.assertFalse((self.home/'escape').exists())
        self.side.write_text(json.dumps(data))
        self.manifest.write_bytes(self.manifest.read_bytes()+b' ')
        with self.assertRaisesRegex(v1.Error, 'inventory'):
            v1.restore_products(self.source, self.target)
        self.assertFalse(self.target.exists())

    def test_interrupted_copy_and_replaced_layout(self):
        v1.save_product_layout(self.source)
        with patch.object(saved_products, 'copy_file', side_effect=OSError('full')), self.assertRaises(v1.Error):
            v1.restore_products(self.source, self.target)
        self.assertFalse((self.target/'products.json').exists())
        original = saved_products.copy_file

        def replace(*args):
            original(*args)
            self.side.write_text('{}')

        with patch.object(saved_products, 'copy_file', replace), self.assertRaises(v1.Error):
            v1.restore_products(self.source, self.home/'other')
        self.assertFalse((self.home/'other/products.json').exists())

    def test_damaged_source_and_linked_layout(self):
        copy = self.home/'keep'
        copy.write_text('keep')
        self.side.symlink_to(copy)
        with self.assertRaises(v1.Error):
            v1.save_product_layout(self.source)
        with self.assertRaises(v1.Error):
            v1.restore_products(self.source, self.target)
        self.assertEqual(copy.read_text(), 'keep')
        self.side.unlink()
        shutil.rmtree(self.fit/'cache')
        with self.assertRaises(v1.Error):
            v1.save_product_layout(self.source)
        self.assertFalse(self.side.exists())
