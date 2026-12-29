"""An offline subset retains the identity and complete bytes of just the selected products."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import integrity, saved_products, v1


class SelectProducts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/'source'
        self.out = self.root.with_name('destination')
        self.rows = []
        for i, (ref, subject) in enumerate([('recipes/left', ''), ('recipes/right', ''),
                                            ('benchmarks/test', 'left'), ('benchmarks/test', 'right')]):
            key = str(i)*32
            path = self.root/key
            (path/'empty').mkdir(parents=True)
            (path/'.hidden').write_bytes(bytes([i]))
            self.rows.append(dict(reference=ref, subject=subject, run_id=key, adopted=i == 0, scratch=i == 1,
                                  commit='' if i < 2 else 'c'*40, content_sha256=integrity.tree_digest(path)))
        self.inventory = dict(format=saved_products.FORMAT, project_id='d'*32, products=self.rows)
        self.manifest = self.root/'products.json'
        self.manifest.write_text(json.dumps(self.inventory))

    def test_cli_all_recipes_copies_complete_trees_and_skips_other_bytes(self):
        (self.root/('2'*32)/'.hidden').unlink()
        result = run('select-products', self.root, '--recipes', '--save-to', self.out, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = dict(self.inventory, products=self.rows[:2])
        self.assertEqual(json.loads(result.stdout), expected)
        self.assertEqual(saved_products.verify(self.out), expected)
        (self.root/('0'*32)/'.hidden').write_bytes(b'new')
        self.assertEqual(saved_products.verify(self.out), expected)
        self.assertTrue((self.out/('0'*32)/'empty').is_dir())

    def test_explicit_order_and_origins(self):
        result = v1.select_saved_products(self.root, self.out, runs=['333333', 'recipes/left'])
        self.assertEqual(result, dict(self.inventory, products=[self.rows[3], self.rows[0]]))
        self.assertEqual(saved_products.verify(self.out), result)
        with self.assertRaises(v1.Error):
            v1.select_saved_products(self.root, self.out, recipes=True)
        self.assertEqual(saved_products.verify(self.out), result)

    def test_bad_selections_and_nested_destination(self):
        for options in [{}, dict(runs=[]), dict(runs=['recipes/left'], recipes=True), dict(recipes=1),
                        dict(runs=['benchmarks/test']), dict(runs=['recipes/left', '000000']),
                        dict(runs=['00000']), dict(runs=['recipes/missing']), dict(runs='recipes/left')]:
            with self.subTest(options=options), self.assertRaises(v1.Error):
                v1.select_saved_products(self.root, self.out, **options)
            self.assertFalse(self.out.exists())
        with self.assertRaises(v1.Error):
            v1.select_saved_products(self.root, self.root/'inside', recipes=True)
        self.assertEqual(saved_products.verify(self.root), self.inventory)

    def test_corrupt_or_linked_payload_cannot_publish(self):
        payload = self.root/('1'*32)/'.hidden'
        payload.write_bytes(b'damaged')
        for target in [self.out, self.out.with_name('linked')]:
            result = run('select-products', self.root, '--run', 'recipes/right', '--save-to', target, database=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertFalse((target/'products.json').exists())
            payload.unlink()
            payload.symlink_to(self.manifest)

    def test_manifest_drift_during_copy(self):
        original = saved_products._copy
        def change(*args):
            original(*args)
            self.manifest.write_text(json.dumps(dict(self.inventory, project_id='f'*32)))
        with patch.object(saved_products, '_copy', side_effect=change), self.assertRaisesRegex(v1.Error, 'changed'):
            v1.select_saved_products(self.root, self.out, recipes=True)
        self.assertFalse((self.out/'products.json').exists())
