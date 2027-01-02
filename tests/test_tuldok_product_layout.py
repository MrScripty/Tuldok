"""Git omits empty directories. Retain strict output verification across a fresh checkout."""
import hashlib
import json
import os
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

        self.peer = self.home/'peer'
        self.pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()

    def recovery(self, **changes):
        options = dict(recover_from=self.peer, expect_inventory=self.pin)
        return v1.restore_products(self.source, self.target, **{**options, **changes})

    def test_earlier_output_changed_while_copying_next_batch_cannot_publish(self):
        rows = self.inventory['products']
        for i in range(15):
            key = f'{i:032x}'
            (self.source/key).mkdir()
            rows.append(dict(rows[1], run_id=key, reference=f'recipes/trial{i}'))
        self.manifest.write_text(json.dumps(self.inventory))
        self.pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        v1.select_saved_products(self.source, self.peer, runs=[EMPTY])
        last = rows[-1]['run_id']
        copy = saved_products._copy

        def damage(directory, target, transfer=None):
            if target.name == last:
                (self.target/FIT/'weights').write_bytes(b'corrupt!')
            copy(directory, target, transfer)

        for method in ('select', 'restore'):
            with self.subTest(method=method):
                self.target = self.home/method
                with patch.object(saved_products, '_copy', damage), self.assertRaises(v1.Error):
                    if method == 'select':
                        v1.select_saved_products(self.source, self.target, recipes=True)
                    else:
                        self.recovery()
                self.assertEqual((self.target/FIT/'weights').read_bytes(), b'corrupt!')
                self.assertFalse((self.target/'products.json').exists())
                self.assertEqual((self.fit/'weights').read_bytes(), b'original')

    def test_undeclared_destination_entry_prevents_publication(self):
        copy = saved_products._copy

        def add_entry(directory, target, transfer=None):
            copy(directory, target, transfer)
            if target == self.target/FIT:
                (self.target/'unexpected').mkdir()

        with patch.object(saved_products, '_copy', add_entry), self.assertRaises(v1.Error):
            v1.select_saved_products(self.source, self.target, recipes=True)
        self.assertTrue((self.target/'unexpected').is_dir())
        self.assertFalse((self.target/'products.json').exists())

    def test_reassemble_incomplete_transfers_offline(self):
        shutil.copytree(self.source, self.peer)
        (self.peer/EMPTY).rmdir()
        (self.fit/'weights').write_bytes(b'corrupt!')
        args = ('restore-products', self.source, '--recover-from', self.peer, '--expect-inventory', self.pin)
        for extra in (('--recover-from', self.peer), ('--expect-inventory', self.pin)):
            self.assertNotEqual(run(*args, *extra, '--save-to', self.target, database=False).returncode, 0)
            self.assertFalse(self.target.exists())
        result = run(*args, '--save-to', self.target, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), self.inventory)
        self.assertEqual(self.manifest.read_bytes(), (self.target/'products.json').read_bytes())
        self.assertEqual(saved_products.verify(self.target), self.inventory)
        self.assertEqual(self.target.stat().st_mode & 0o077, 0)
        self.assertEqual((self.fit/'weights').read_bytes(), b'corrupt!')
        self.assertFalse((self.peer/EMPTY).exists())
        (self.peer/FIT/'weights').write_bytes(b'changed!')
        self.assertEqual((self.target/FIT/'weights').read_bytes(), b'original')
        with self.assertRaises(v1.Error):
            self.recovery()

    def test_fill_missing_files_recovers_complementary_trees(self):
        shutil.copytree(self.source, self.peer)
        (self.fit/'weights').unlink()
        (self.fit/'a'/'empty').rmdir()
        (self.peer/FIT/'a'/'音 1').rmdir()
        (self.peer/FIT/'empty.dat').unlink()
        (self.peer/EMPTY).rmdir()
        with self.assertRaises(v1.Error):
            self.recovery()
        self.assertFalse((self.target/'products.json').exists())
        self.target = self.home/'assembled'
        self.assertEqual(self.recovery(fill_missing_files=True), self.inventory)
        self.assertEqual((self.target/'products.json').read_bytes(), self.manifest.read_bytes())
        self.assertEqual(saved_products.verify(self.target), self.inventory)
        self.assertEqual((self.target/FIT/'weights').read_bytes(), b'original')
        self.assertTrue((self.target/FIT/'a'/'音 1').is_dir())
        self.assertTrue((self.target/FIT/'a'/'empty').is_dir())
        self.assertFalse((self.fit/'weights').exists())
        self.assertFalse((self.peer/FIT/'empty.dat').exists())

    def test_filling_keeps_the_primary_file_and_rejects_unverified_results(self):
        shutil.copytree(self.source, self.peer)
        path, other = self.fit/'weights', self.peer/FIT/'weights'
        other.write_bytes(b'bad peer')
        self.assertEqual(self.recovery(fill_missing_files=True), self.inventory)
        self.assertEqual((self.target/FIT/'weights').read_bytes(), b'original')
        other.write_bytes(b'original')
        path.write_bytes(b'bad main')
        self.target = self.home/'damaged'
        with self.assertRaisesRegex(v1.Error, 'differs from run'):
            self.recovery(fill_missing_files=True)
        self.assertFalse((self.target/'products.json').exists())
        self.target = self.home/'ordinary'
        self.assertEqual(self.recovery(), self.inventory)
        path.unlink()
        other.unlink()
        self.target = self.home/'neither'
        with self.assertRaisesRegex(v1.Error, 'differs from run'):
            self.recovery(fill_missing_files=True)
        self.assertFalse((self.target/'products.json').exists())

    def test_fill_rejects_links_special_entries_and_conflicting_kinds(self):
        shutil.copytree(self.source, self.peer)
        leaf = self.peer/FIT/'weights'
        leaf.unlink()
        for kind in ('link', 'directory', 'fifo', 'absent-link'):
            self.target = self.home/kind
            if kind == 'directory':
                leaf.mkdir()
            elif kind == 'fifo':
                os.mkfifo(leaf)
            else:
                if kind == 'absent-link':
                    (self.fit/'weights').unlink()
                leaf.symlink_to(self.manifest)
            with self.subTest(kind=kind), self.assertRaises(v1.Error):
                self.recovery(fill_missing_files=True)
            self.assertFalse((self.target/'products.json').exists())
            if kind == 'directory':
                leaf.rmdir()
            else:
                leaf.unlink()

    def test_fill_requires_explicit_recovery_and_rechecks_both_inventories(self):
        shutil.copytree(self.source, self.peer)
        for options in ({'recover_from': None}, {'expect_inventory': None}, {'expect_inventory': '0'*64},
                        {'fill_missing_files': 1}):
            with self.subTest(options=options), self.assertRaises(v1.Error):
                self.recovery(**{'fill_missing_files': True, **options})
            self.assertFalse(self.target.exists())
        (self.fit/'weights').unlink()
        original = saved_products._copy_verified_sources

        def change(*args):
            original(*args)
            with (self.peer/'products.json').open('ab') as stream:
                stream.write(b' ')

        with patch.object(saved_products, '_copy_verified_sources', change), self.assertRaisesRegex(v1.Error, 'changed'):
            self.recovery(fill_missing_files=True)
        self.assertFalse((self.target/'products.json').exists())

    def test_recovery_refuses_conflicts_and_source_destinations(self):
        shutil.copytree(self.source, self.peer)
        for options in (dict(expect_inventory=None), dict(expect_inventory='0'*64),
                        dict(recover_from=None), dict(recover_from=False), dict(recover_from=self.source)):
            with self.subTest(options=options), self.assertRaises(v1.Error):
                self.recovery(**options)
        for folder in (self.source, self.peer):
            with self.assertRaises(v1.Error):
                v1.restore_products(self.source, folder/'nested', recover_from=self.peer, expect_inventory=self.pin)
        meta = self.peer/'products.json'
        for change in ('project_id', 'commit', 'content_sha256'):
            data = json.loads(self.manifest.read_bytes())
            row = data if change == 'project_id' else data['products'][0]
            row[change] = 'e'*len(row[change])
            meta.write_text(json.dumps(data))
            with self.assertRaises(v1.Error):
                self.recovery()
        self.assertFalse(self.target.exists())

    def test_recovery_fails_closed_on_races_and_malformed_peer(self):
        shutil.copytree(self.source, self.peer)
        shutil.rmtree(self.fit)
        peer_file = self.peer/FIT/'weights'
        original = saved_products._copy

        def race(*args, **kwargs):
            original(*args, **kwargs)
            self.manifest.write_bytes(self.manifest.read_bytes() + b' ')

        with patch.object(saved_products, '_copy', race), self.assertRaises(v1.Error):
            self.recovery()
        self.assertFalse((self.target/'products.json').exists())
        self.manifest.write_text(json.dumps(self.inventory, indent=3)+'\n')
        for case in ('changed', 'symlink', 'missing'):
            self.target = self.home/case
            if case == 'changed':
                peer_file.write_bytes(b'corrupt!')
            elif case == 'symlink':
                peer_file.unlink()
                source = self.home/'other'
                source.write_bytes(b'original')
                peer_file.symlink_to(source)
            else:
                peer_file.unlink()
            with self.subTest(case=case), self.assertRaises(v1.Error):
                self.recovery()
            self.assertFalse((self.target/'products.json').exists())

    def test_recovery_prefers_verified_original_and_requires_stable_membership(self):
        self.assertEqual(v1.capabilities()['product_layout']['recovery_arguments'],
                         ['recover_from', 'expect_inventory', 'fill_missing_files'])
        shutil.copytree(self.source, self.peer)
        (self.peer/FIT/'weights').write_bytes(b'corrupt!')
        self.assertEqual(self.recovery(), self.inventory)
        self.assertEqual(saved_products.verify(self.target), self.inventory)
        self.target = self.home/'retry'
        copy = saved_products._copy_verified

        def changed(*args):
            copy(*args)
            (self.peer/EMPTY).rmdir()

        with patch.object(saved_products, '_copy_verified', changed), self.assertRaisesRegex(v1.Error, 'membership'):
            self.recovery()
        self.assertFalse((self.target/'products.json').exists())
        self.target = self.home/'third'
        (self.peer/'unexpected').touch()
        with self.assertRaisesRegex(v1.Error, 'Unexpected'):
            self.recovery()
        self.assertFalse(self.target.exists())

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
