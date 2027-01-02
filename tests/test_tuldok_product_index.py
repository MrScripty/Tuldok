"""A local page must describe only the verified directory and leave its bytes alone."""
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote

from test_tuldok_project_cli import run
from tuldok_project import integrity, product_index, saved_products


class Page(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.links, self.tags = [], []
        self.feed(content)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == 'a':
            self.links.append(dict(attrs)['href'])


class Index(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent = Path(temp.name)
        self.root = self.parent / 'a #1 & 2?%'
        self.root.mkdir()
        self.page = self.parent / (self.root.name + '.html')
        self.rows = []
        for i, (ref, subject) in enumerate([('recipes/model', ''), ('benchmarks/test', 'model'),
                                             ('datasets/numbers', '')]):
            run_id = str(i) * 32
            tree = self.root / run_id
            (tree / '.nested').mkdir(parents=True)
            (tree / '.nested' / 'state.bin').write_bytes(b'private payload')
            if not i:
                (tree / '<img src=x>.html').write_text('hidden')
                (tree / 'name\nwith\udcff').touch()
            self.rows.append(dict(reference=ref, subject=subject, run_id=run_id, commit='a'*40 if i == 1 else '',
                                  scratch=i == 0, adopted=i == 2, content_sha256=integrity.tree_digest(tree)))
        self.inventory = dict(format=saved_products.FORMAT, project_id='e'*32, products=self.rows)
        (self.root / 'products.json').write_text(json.dumps(self.inventory))

    def test_input_run_is_missing_even_when_its_replacement_is_here(self):
        model, score, data = [row['run_id'] for row in self.rows]
        previous = 'd'*32
        edge = dict(reference='recipes/model', run_id=previous, output=None)
        inputs = {model: None, score: {'{recipe}': edge}, data: None}
        self.inventory.update(format='tuldok_saved_products_v2', inputs=inputs)
        (self.root / 'products.json').write_text(json.dumps(self.inventory))
        product_index.create(self.root)
        html = self.page.read_text()
        self.assertIn('outside this copy', html)
        self.assertIn(previous, html)
        self.assertNotIn('Used by <a', html)
        self.assertFalse(any(link.startswith('#run-') for link in Page(html).links))

    def test_guide_links_exact_runs_in_both_directions(self):
        model, score, data = [row['run_id'] for row in self.rows]
        edge = dict(reference='recipes/model', run_id=model, output=None)
        inputs = {model: None, score: {'{recipe}': edge}, data: None}
        self.inventory.update(format='tuldok_saved_products_v2', inputs=inputs)
        (self.root / 'products.json').write_text(json.dumps(self.inventory))
        product_index.create(self.root)
        html = self.page.read_text()
        self.assertIn(f'Subject model → <a href="#run-{model}">recipes/model</a>', html)
        self.assertIn(f'Used by <a href="#run-{score}">benchmarks/test · model</a>', html)
        self.assertEqual(html.count('Input history unavailable'), 2)
        self.assertFalse({'script', 'img', 'iframe', 'object', 'base'} & set(Page(html).tags))

    def test_bad_recorded_inputs_are_refused(self):
        model, score, data = [row['run_id'] for row in self.rows]
        edge = dict(reference='recipes/model', run_id=model, output=None)
        inputs = {model: None, score: {'{recipe}': edge}, data: None}
        self.inventory.update(format='tuldok_saved_products_v2', inputs=inputs)
        path = self.root / 'products.json'
        path.write_text(json.dumps(self.inventory))
        self.assertEqual(saved_products.verify(self.root), self.inventory)
        for bad in [{}, {**inputs, score: None}, {**inputs, data: {}},
                    {**inputs, score: {'<img>': edge}}, {**inputs, score: {'{recipe}': dict(edge, run_id=data)}},
                    {**inputs, score: {'{recipe}': dict(edge, output='weights')}},
                    {**inputs, score: {'{recipe}': dict(edge, private='path')}},
                    {**inputs, score: {'x': dict(edge, run_id='oops')}}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path.write_text(json.dumps(dict(self.inventory, inputs=bad)))
                product_index.create(self.root)
            self.assertFalse(self.page.exists())
        self.rows[0].update(scratch=False, commit='b'*40)
        inputs[model] = {'base': edge}
        path.write_text(json.dumps(self.inventory))
        with self.assertRaisesRegex(ValueError, 'cycle'):
            saved_products.verify(self.root)

    def test_offline_index_moves_with_the_copy(self):
        result = run('verify-products', self.root, '--index', '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), self.inventory)
        self.assertEqual(self.page.stat().st_mode & 0o077, 0)
        html = self.page.read_text()
        self.assertNotIn(str(self.parent), html)
        self.assertNotIn('private payload', html)
        self.assertNotIn('hidden', html)
        for text in ['recipes/model', 'benchmarks/test', 'Working files', 'Adopted', 'a'*40,
                     '.nested/state.bin', '&lt;img src=x&gt;.html', '51 bytes', '5 files']:
            self.assertIn(text, html)
        page = Page(html)
        self.assertLess(html.index('recipes/model'), html.index('benchmarks/test'))
        self.assertIn('aria-label="Open folder for benchmarks/test · model"', html)
        self.assertFalse({'script', 'img', 'iframe', 'object', 'base'} & set(page.tags))
        moved = self.parent / 'moved'
        moved.mkdir()
        self.page.rename(moved / self.page.name)
        self.root.rename(moved / self.root.name)
        root = moved / self.root.name
        self.assertEqual(saved_products.verify(root), self.inventory)
        links = [link for link in page.links if not link.startswith('#')]
        self.assertTrue(all(link.startswith('./a%20%231%20%26%202%3F%25/') for link in links))
        self.assertEqual({(moved / unquote(link)).resolve(strict=True) for link in links}, set(root.iterdir()))

    def test_index_is_never_published_on_damage_or_replaced(self):
        file = self.root / self.rows[-1]['run_id'] / '.nested/state.bin'
        file.write_bytes(b'X' * len(file.read_bytes()))
        result = run('verify-products', self.root, '--index', database=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn('differs from run', result.stderr)
        self.assertFalse(self.page.exists())
        file.write_bytes(b'private payload')
        self.page.write_text('keep')
        self.assertEqual(run('verify-products', self.root, '--index', database=False).returncode, 1)
        self.assertEqual(self.page.read_text(), 'keep')
        self.page.unlink()
        self.page.symlink_to(self.parent / 'absent')
        self.assertEqual(run('verify-products', self.root, '--index', database=False).returncode, 1)
        self.assertTrue(self.page.is_symlink())
        self.assertFalse(self.page.exists())

    def test_one_walk_per_product_and_no_partial_page_after_publication_error(self):
        with patch.object(integrity, 'tree_digest', wraps=integrity.tree_digest) as walk, \
                patch.object(os, 'link', side_effect=OSError('disk full')):
            with self.assertRaisesRegex(OSError, 'disk full'):
                product_index.create(self.root)
        self.assertEqual(walk.call_count, len(self.rows))
        self.assertEqual(list(self.parent.iterdir()), [self.root])

    def test_verify_refuses_changes_during_the_last_output_walk(self):
        manifest = self.root / 'products.json'
        unexpected = self.root / 'unexpected'

        def replace():
            manifest.write_text(json.dumps(dict(self.inventory, project_id='b'*32)))

        for edit in (replace, unexpected.mkdir):
            def record(run, path, size):
                if run == self.rows[-1]['run_id']:
                    edit()

            with self.subTest(edit=edit):
                try:
                    with self.assertRaisesRegex(ValueError, 'inventory|metadata'):
                        saved_products.verify(self.root, record=record)
                finally:
                    manifest.write_text(json.dumps(self.inventory))
                    if unexpected.exists():
                        unexpected.rmdir()
                self.assertEqual(saved_products.verify(self.root), self.inventory)

    def test_no_index_when_inventory_changes_during_rendering(self):
        write = product_index._write
        manifest = self.root / 'products.json'

        def rewrite(*args):
            write(*args)
            manifest.write_text(json.dumps(dict(self.inventory, project_id='b'*32)))

        with patch.object(product_index, '_write', rewrite), self.assertRaisesRegex(ValueError, 'metadata'):
            product_index.create(self.root)
        self.assertEqual(list(self.parent.iterdir()), [self.root])
        self.assertEqual(saved_products.verify(self.root)['project_id'], 'b'*32)

    def test_index_keeps_a_concurrent_publication(self):
        link = os.link

        def publish(source, destination):
            self.page.write_text('first writer')
            link(source, destination)

        with patch.object(os, 'link', publish), self.assertRaises(FileExistsError):
            product_index.create(self.root)
        self.assertEqual(self.page.read_text(), 'first writer')
        self.assertCountEqual(self.parent.iterdir(), [self.root, self.page])

    def test_page_bounds_leave_normal_verification_available(self):
        for key in ['MAX_FILES', 'MAX_PATH_BYTES']:
            with self.subTest(key=key), patch.object(product_index, key, 1):
                with self.assertRaisesRegex(ValueError, 'without --index'):
                    product_index.create(self.root)
                self.assertFalse(self.page.exists())
                self.assertEqual(saved_products.verify(self.root), self.inventory)

    def test_index_refuses_links_to_another_copy_or_file(self):
        alias = self.parent / 'alias'
        alias.symlink_to(self.root)
        with self.assertRaisesRegex(ValueError, 'symbolic link'):
            product_index.create(alias)
        file = self.root / self.rows[0]['run_id'] / '.nested/state.bin'
        file.unlink()
        file.symlink_to(self.root / 'products.json')
        with self.assertRaises(OSError):
            product_index.create(self.root)
        self.assertFalse(self.page.exists())
