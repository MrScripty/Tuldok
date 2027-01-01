"""Compare independent copies without contacting a project or database."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from test_tuldok_project_weights import packed, safetensors
from tuldok_project import integrity, saved_products, v1


def tensor(value, dtype='F32', name='w', tag='a'):
    return safetensors([(name, dtype, (1,), packed(dtype, [value]))], metadata={'tag': tag})


class ProductDiff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.left, self.right = [Path(tmp.name) / name for name in ('before', 'after')]
        for root in (self.left, self.right):
            root.mkdir()
        self.args = self.left, self.right

    def add(self, root, key, files, *, ref='recipes/model', subject='', origin='commit', project='0'):
        directory = root / key.zfill(32)
        directory.mkdir()
        for name, value in files.items():
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if value is None:
                path.mkdir()
            else:
                path.write_bytes(value)
        manifest = root / saved_products.MANIFEST
        rows = json.loads(manifest.read_bytes())['products'] if manifest.exists() else []
        rows.append(dict(reference=ref, subject=subject, run_id=directory.name,
                         commit=key.zfill(40) if origin == 'commit' else '', adopted=origin == 'adopted',
                         scratch=origin == 'scratch', content_sha256=integrity.tree_digest(directory)))
        manifest.write_text(json.dumps(dict(format=saved_products.FORMAT, project_id=project * 32, products=rows)))
        return directory

    def cli(self, *options):
        return run('compare-products', *self.args, *options, database=False)

    def test_matches_subjects_across_reordered_runs_and_revisions(self):
        self.add(self.left, '1', {'data': b'x'}, subject='a')
        self.add(self.left, '2', {}, subject='b')
        self.add(self.right, '2', {}, subject='b')
        self.add(self.right, '3', {'data': b'x'}, subject='a')
        result = self.cli('--require-identical', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data['identical'])
        self.assertEqual(data['shared_runs'], 1)
        self.assertEqual([(p['subject'], p['same_run']) for p in data['products']], [('a', False), ('b', True)])
        self.assertEqual(data['products'][0]['after']['commit'], '3'.zfill(40))

    def test_renamed_empty_product_and_replaced_directory(self):
        self.add(self.left, '1', {}, ref='recipes/a')
        self.add(self.right, '2', {}, ref='recipes/b')
        self.add(self.left, '3', {'dir': None, 'gone': b'x'}, origin='scratch')
        self.add(self.right, '4', {'dir': b'x', 'new/empty': None}, origin='adopted')
        report = v1.compare_saved_products(*self.args)
        spec = v1.capabilities()['offline_evidence']['compare_saved_products']
        self.assertEqual(report['format'], spec['result_format'])
        self.assertEqual(set(report), set(spec['result_keys']))
        self.assertEqual([r['state'] for r in report['products']], ['removed', 'added', 'changed'])
        self.assertEqual(report['changed_products'], 3)
        self.assertEqual(report['differences'], 4)
        changes = report['products'][-1]['changes']
        self.assertEqual([c['path'] for c in changes], ['dir', 'gone', 'new', 'new/empty'])
        self.assertEqual(changes[0]['before'], 'directory')
        self.assertEqual(changes[3]['after'], 'directory')
        self.assertIsNone(changes[1]['after'])
        result = self.cli('--require-identical', '--limit', 1)
        self.assertEqual(result.returncode, 3, result.stderr)
        for word in ('scratch', 'adopted', 'Increase --limit'):
            self.assertIn(word, result.stdout)

    def test_global_cap_cannot_skip_a_damaged_later_run(self):
        for i in range(10):
            self.add(self.left, str(i), {'x': b'1'}, subject=f's{i}')
            last = self.add(self.right, str(i + 10), {'x': b'2'}, subject=f's{i}')
        report = v1.compare_saved_products(*self.args, limit=1)
        self.assertEqual(report['differences'], 10)
        self.assertTrue(report['truncated'])
        self.assertEqual(sum(len(p['changes']) for p in report['products']), 1)
        (last / 'x').write_bytes(b'3')
        result = self.cli('--require-identical', '--limit', 1, '--json')
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)

    def test_identity_checks_and_links(self):
        self.add(self.left, 'a', {'x': b'1'})
        other = self.add(self.right, 'a', {'x': b'2'}, project='2')
        with self.assertRaisesRegex(v1.Error, 'same project'):
            v1.compare_saved_products(*self.args)
        path = self.right / saved_products.MANIFEST
        inv = json.loads(path.read_bytes())
        inv['project_id'] = '0' * 32
        path.write_text(json.dumps(inv))
        with self.assertRaisesRegex(v1.Error, 'Conflicting'):
            v1.compare_saved_products(*self.args)
        inv['products'][0]['run_id'] = 'b'.zfill(32)
        path.write_text(json.dumps(inv))
        root = other.rename(self.right / 'b'.zfill(32))
        (root / 'x').unlink()
        (root / 'x').symlink_to(path)
        with self.assertRaises(v1.Error):
            v1.compare_saved_products(*self.args)
        (root / 'x').unlink()
        root.rmdir()
        root.symlink_to(self.left / 'a'.zfill(32))
        with self.assertRaisesRegex(v1.Error, 'links'):
            v1.compare_saved_products(*self.args)

    def test_inventory_pins_cover_both_exports_and_reversed_scan_order(self):
        for root, key in zip(self.args, ('1', '2')):
            self.add(root, key, {'w.safetensors': tensor(int(key))})
        left, right = [hashlib.sha256((p/'products.json').read_bytes()).hexdigest() for p in self.args]
        flags = ('--expect-inventory', left, '--expect-other-inventory', right)
        expected = v1.compare_saved_products(*self.args, check_weights='python')
        self.assertEqual(expected['weight_scans'], 1)
        result = self.cli('--json', '--check-weights', 'python', *flags)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), expected)
        for bad in (flags[:2], flags[2:], flags+flags[:2], flags+flags[2:], (flags[0], right, flags[2], left)):
            result = self.cli('--json', *bad)
            self.assertEqual((result.returncode, result.stdout), (1, ''))
        with patch.object(saved_products, '_read_ahead', side_effect=AssertionError):
            for a, b in ((left, None), (None, right), (left, left), (False, right), (left, right+'\n')):
                with self.subTest(a=a, b=b), self.assertRaises(v1.Error):
                    v1.compare_saved_products(*self.args, expect_inventory=a, expect_other_inventory=b)
        # Equivalent JSON with different bytes cannot satisfy the original digest.
        original = saved_products._verify_run

        def rewrite(root, item, **options):
            original(root, item, **options)
            if root == self.right:
                with (root/'products.json').open('ab') as handle:
                    handle.write(b' ')

        with patch.object(saved_products, '_verify_run', rewrite), self.assertRaisesRegex(v1.Error, 'digest'):
            v1.compare_saved_products(*self.args, expect_inventory=left, expect_other_inventory=right)

    def test_final_metadata_check(self):
        self.add(self.left, '1', {})
        self.add(self.right, '2', {})
        original = saved_products._verify_run

        def swap(root, item, **kwargs):
            original(root, item, **kwargs)
            if root == self.right:
                (self.left / 'stray').touch()

        with patch.object(saved_products, '_verify_run', swap), self.assertRaises(v1.Error):
            v1.compare_saved_products(*self.args)

    def test_filename_bytes_and_options(self):
        name = 'bad\n\udcff'
        self.add(self.left, '1', {})
        self.add(self.right, '2', {name: b'x'})
        self.assertIn(ascii(name), self.cli().stdout)
        self.assertEqual(json.loads(self.cli('--json').stdout)['products'][0]['changes'][0]['path'], name)
        for options in [dict(limit=n) for n in (True, -1, 0, 10001)] + [dict(check_weights='unknown')]:
            with self.assertRaises(v1.Error):
                v1.compare_saved_products(*self.args, **options)

    def test_numerical_match_does_not_override_bytes_or_claim_partial_agreement(self):
        names = ['same', 'different', 'nonfinite', 'missing', 'wide']
        before = [tensor(1)] * 4 + [tensor(2**62, 'I64')]
        after = [tensor(1, tag='b'), tensor(2), tensor(float('inf')), tensor(1, name='other'),
                 tensor(2**62 + 1, 'I64')]
        for root, key, values in ((self.left, '1', before), (self.right, '2', after)):
            self.add(root, key, {f'{n}.safetensors': v for n, v in zip(names, values)})
        result = self.cli('--json', '--require-identical', '--check-weights', 'python')
        self.assertEqual(result.returncode, 3, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['weight_scans'], 5)
        scans = {c['path'].split('.')[0]: c['weights'] for c in report['products'][0]['changes']}
        self.assertEqual([scans[n]['values_equal'] for n in names], [True, False, None, None, None])
        self.assertEqual(scans['different']['largest_change'], 1)
        self.assertEqual(scans['nonfinite']['nonfinite'], 1)
        self.assertFalse(scans['missing']['coverage']['complete'])
        self.assertTrue(scans['wide']['coverage']['wide_integers'])

    def test_weight_scan_only_opens_displayed_changed_pairs_when_requested(self):
        self.add(self.left, '1', {'a.pt': b'a', 'b.safetensors': b'x', 'c.safetensors': b'old'})
        self.add(self.right, '2', {'a.pt': b'b', 'b.safetensors': b'y', 'd.safetensors': b'new'})
        self.assertEqual(v1.compare_saved_products(*self.args)['weight_scans'], 0)
        report = v1.compare_saved_products(*self.args, check_weights='python', limit=1)
        self.assertEqual(report['weight_scans'], 0)
        result = self.cli('--check-weights', 'python', '--json')
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
        self.assertNotIn('Traceback', result.stderr)
