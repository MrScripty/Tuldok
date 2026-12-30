"""A saved output can identify its producer, separately from any full project backup."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import integrity, research_collection as maps, research_results, saved_products, v1


class MapResults(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / 'library.json'
        self.project = 'a' * 32
        self.first = 'b' * 40
        self.next = 'c' * 40
        entry = dict(id='origin', title='First fit', links={}, models=[], project=self.project,
                     revision=self.first, report='retained.html')
        self.before = json.dumps(dict(format=maps.FORMAT, studies=[
            entry, dict(entry, id='variant', revision=self.next, links={'origin': ['Design']}),
            dict(entry, id='different', project='d'*32)])).encode()
        self.path.write_bytes(self.before)

    def save(self, name, *entries):
        folder = self.root / name
        products = []
        for i, (reference, revision, status) in enumerate(entries):
            directory = folder / f'{i:032x}'
            directory.mkdir(parents=True)
            (directory / 'file').write_text(reference)
            products.append(dict(run_id=directory.name, reference=reference, subject='', commit=revision,
                                 scratch=status == 'scratch', adopted=status == 'adopted',
                                 content_sha256=integrity.tree_digest(directory)))
        raw = json.dumps(dict(format=saved_products.FORMAT, project_id=self.project, products=products)).encode()
        (folder / 'products.json').write_bytes(raw)
        return folder, hashlib.sha256(raw).hexdigest()

    def test_exact_producers_across_revisions_preview_apply_and_repeat(self):
        pair = self.save('private', ('recipes/fit', self.first, ''), ('benchmarks/test', self.next, ''),
                         ('recipes/draft', self.first, 'scratch'), ('steps/import', '', 'adopted'),
                         ('datasets/unknown', 'e'*40, ''))
        args = ['map-results', self.path, '--products', *pair, '--products', *pair, '--json']
        preview = run(*args, '--check', database=False)
        self.assertEqual(preview.returncode, 3, preview.stderr)
        self.assertEqual(self.path.read_bytes(), self.before)
        applied = run(*args, database=False)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertEqual(json.loads(preview.stdout), dict(json.loads(applied.stdout), check=True))
        self.assertEqual(json.loads(applied.stdout), dict(check=False, inventories=1, matched=2, unmapped=1,
                                                         unpinned=2, updated=['origin', 'variant']))
        after = self.path.read_bytes()
        self.assertNotIn(b'private', after)
        data = json.loads(after)
        for study, counts in zip(data['studies'], [(1, 0), (0, 1)]):
            self.assertEqual(study.pop('savedResults'), [dict(project=self.project, revision=study['revision'],
                             sha256=pair[1], recipes=counts[0], benchmarks=counts[1], other=0)])
        self.assertEqual(data, json.loads(self.before))
        self.assertEqual(run(*args, '--check', database=False).returncode, 0)
        self.assertEqual(self.path.read_bytes(), after)

    def test_verify_every_copy_and_reject_conflicting_run_identity(self):
        first = self.save('original', ('recipes/fit', self.first, ''))
        other = self.save('other', ('steps/analysis', self.next, ''))
        copy = self.save('copy', ('recipes/fit', self.first, ''))
        self.assertEqual(first[1], copy[1])
        (copy[0] / ('0'*32) / 'file').write_text('changed')
        for pair in [copy, other, (first[0], 'f'*64), (first[0], 'none')]:
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                research_results.record(self.path, [first, pair])
            self.assertEqual(self.path.read_bytes(), self.before)

    def test_unmatched_output_corruption_and_concurrent_changes_leave_map_intact(self):
        pair = self.save('saved', ('datasets/data', self.first, ''), ('recipes/old', 'e'*40, ''))
        verify = saved_products.verify

        def concurrent(root):
            inventory = verify(root)
            self.path.write_bytes(self.before + b' ')
            return inventory

        with patch.object(saved_products, 'verify', concurrent), self.assertRaisesRegex(ValueError, 'changed'):
            research_results.record(self.path, [pair])
        self.assertEqual(self.path.read_bytes(), self.before + b' ')
        with patch.object(maps, 'MAP_LIMIT', len(self.before)+2), self.assertRaisesRegex(ValueError, '8 MiB'):
            research_results.record(self.path, [pair])
        (pair[0] / f'{1:032x}' / 'file').unlink()
        result = run('map-results', self.path, '--products', *pair, '--json', database=False)
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('verify-products', result.stderr)
        self.assertEqual(self.path.read_bytes(), self.before + b' ')

    def test_refuse_bad_metadata_and_preserve_multiple_inventories(self):
        pair = self.save('data', ('datasets/data', self.first, ''))
        second = self.save('more', ('datasets/data', self.first, ''), ('steps/inspect', self.first, ''))
        research_results.record(self.path, [second, pair])
        data = json.loads(self.path.read_bytes())
        records = data['studies'][0]['savedResults']
        self.assertEqual([r['sha256'] for r in records], sorted([pair[1], second[1]]))
        self.assertEqual(sum(r['other'] for r in records), 3)
        for change in [dict(project='d'*32), dict(revision=self.next), dict(other=0), dict(other=True),
                       dict(other=1.5), dict(path='private'), dict(sha256='bad')]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                maps._load(json.dumps(dict(format=maps.FORMAT, studies=[
                    dict(data['studies'][0], savedResults=[dict(records[0], **change)])])).encode())
        records.append(records[0])
        with self.assertRaises(ValueError):
            maps._load(json.dumps(data).encode())

    def test_python_preview_and_input_contract(self):
        self.assertTrue(v1.capabilities()['map_results']['check'])
        pair = self.save('source', ('recipes/network', self.next, ''))
        self.assertEqual(v1.map_results(self.path, [pair], check=True)['updated'], ['variant'])
        for products in (None, [], pair, [pair[:1]], [(self.root, 10)], [(None, pair[1])]):
            with self.subTest(products=products), self.assertRaises(v1.Error):
                v1.map_results(self.path, products)
        with self.assertRaises(v1.Error):
            v1.map_results(self.path, [pair], check='false')
        self.assertEqual(self.path.read_bytes(), self.before)
