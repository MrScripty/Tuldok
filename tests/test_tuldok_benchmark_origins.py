"""Compare recorded fits and selections without treating replay as independent training."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import integrity, saved_products, v1


class Origins(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.left, self.right = (Path(temp.name)/s for s in ('first', 'second'))
        self.pin = self.export(self.left, 0)
        self.other = self.export(self.right, 10)

    def export(self, root, offset):
        rows, inputs = [], {}

        def add(number, ref, payload, subject='', **edges):
            key = f'{number:032x}'
            folder = root/key
            folder.mkdir(parents=True)
            (folder/'result').write_bytes(payload)
            rows.append(dict(reference=ref, subject=subject, run_id=key, content_sha256=integrity.tree_digest(folder),
                             commit='f'*40, scratch=False, adopted=False))
            inputs[key] = edges
            return dict(run_id=key, reference=ref, output=None)

        source = add(1, 'steps/raw', b'input')
        dataset = add(2, 'datasets/data', b'dataset', raw=source)
        fit = add(3, 'recipes/fit', b'weights', data=dict(dataset, output='train'))
        other = add(4+offset, 'recipes/other', b'weights', data=dict(dataset, output='train'))
        for i, (name, model) in enumerate([('a', fit), ('b', fit), ('c', other)]):
            edges = {'{recipe}': model}
            if i < 2:
                edges['data'] = dict(dataset, output='test' if not i else 'validation')
            add(5+i+(offset if i else 0), 'benchmarks/test', b'score', subject=name, **edges)
        add(9, 'steps/unrelated', b'ignore')
        raw = json.dumps(dict(format=saved_products.WITH_INPUTS, project_id='d'*32,
                              products=rows, inputs=inputs)).encode()
        (root/'products.json').write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def audit(self, **options):
        return v1.audit_saved_benchmark(self.left, 'test', against=self.right, **options)

    def test_repeated_scores_shared_fits_and_matching_bytes_are_distinct(self):
        report = self.audit(expect=self.pin, expect_against=self.other)
        self.assertEqual(report['inventories'], [self.pin, self.other])
        self.assertEqual(len(report['products']), 10)
        self.assertEqual(len(report['subjects']), 6)
        self.assertEqual(report['repeated_evaluations'], [f'{5:032x}'])
        self.assertEqual(report['shared_fits'], [f'{3:032x}'])
        self.assertEqual(report['matching_fit_trees'], [[f'{n:032x}' for n in (3, 4, 14)]])
        roles = {(r['stage'], r['name']): r for r in report['roles']}
        self.assertEqual(len(roles['fit', 'data']['variants']), 1)
        evaluation = roles['evaluation', 'data']
        self.assertEqual({v['output'] for v in evaluation['variants']}, {'test', 'validation'})
        self.assertEqual(evaluation['missing'], ['1/c', '2/c'])
        self.assertEqual(roles['fit', 'data']['variants'][0]['members'], list(report['subjects']))
        single = v1.audit_saved_benchmark(self.left, 'test')
        self.assertEqual(single['repeated_evaluations'], [])
        self.assertEqual(single['shared_fits'], report['shared_fits'])

    def test_same_export_twice_does_not_make_a_shared_fit(self):
        report = v1.audit_saved_benchmark(self.left, 'test', against=self.left)
        self.assertEqual(report['shared_fits'], [f'{3:032x}'])
        self.assertEqual(len(report['repeated_evaluations']), 3)
        self.assertEqual(len(report['matching_fit_trees'][0]), 2)

    def test_selected_file_is_hashed_in_the_same_walk(self):
        with patch.object(integrity, 'tree_digest', wraps=integrity.tree_digest) as walk:
            report = self.audit(fit_file='result')
        self.assertEqual(walk.call_count, 14)
        self.assertEqual(report['matching_fit_files'], report['matching_fit_trees'])
        self.assertEqual(len(report['fit_digests']), 3)
        self.assertEqual(set(report['fit_digests'].values()), {hashlib.sha256(b'weights').hexdigest()})
        self.assertEqual(len(report['matching_evaluation_trees'][0]), 5)
        for name in ('none', '', '../result', '/file', 8, 'x'*4097, 'bad\nname'):
            with self.subTest(name=name), self.assertRaises(v1.Error):
                self.audit(fit_file=name)
        self.assertIsNone(self.audit()['matching_fit_files'])

    def test_different_training_logs_do_not_hide_matching_weights(self):
        run_id = f'{14:032x}'
        tree = self.right/run_id
        path = self.right/'products.json'
        inv = json.loads(path.read_bytes())
        item = next(row for row in inv['products'] if row['run_id'] == run_id)
        (tree/'log').write_bytes(b'elapsed')
        item['content_sha256'] = integrity.tree_digest(tree)
        path.write_text(json.dumps(inv))
        report = self.audit(fit_file='result')
        self.assertNotIn(run_id, report['matching_fit_trees'][0])
        self.assertIn(run_id, report['matching_fit_files'][0])
        (tree/'result').unlink()
        (tree/'result').mkdir()
        item['content_sha256'] = integrity.tree_digest(tree)
        path.write_text(json.dumps(inv))
        with self.assertRaisesRegex(v1.Error, run_id):
            self.audit(fit_file='result')

    def test_cli_and_capability(self):
        args = ('audit-benchmark', self.left, 'test', '--against', self.right,
                '--expect-inventory', self.pin, '--expect-against', self.other, '--fit-file', 'result')
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report, self.audit(fit_file='result'))
        spec = v1.capabilities()['offline_evidence']['audit_saved_benchmark']
        self.assertEqual(spec['result_format'], report['format'])
        self.assertEqual(set(spec['result_keys']), set(report))
        text = run(*args, database=False)
        for word in ('1/c', '2/b', 'validation', 'train', 'Shared fit', 'Matching fit trees', 'Matching fit files', 'Repeated evaluation'):
            self.assertIn(word, text.stdout)
        for extra in [('--against', self.left), ('--expect-inventory', self.pin)]:
            bad = run(*args, *extra, '--json', database=False)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(bad.stdout, '')

    def test_checks_nested_bytes_pins_and_ignores_unrelated_payload(self):
        (self.right/f'{9:032x}'/'result').write_bytes(b'other')
        self.audit()
        for options in [dict(expect=self.other), dict(expect_against=self.pin)]:
            with self.assertRaises(v1.Error):
                self.audit(**options)
        with self.assertRaises(v1.Error):
            v1.audit_saved_benchmark(self.left, 'test', expect_against=self.other)
        (self.right/f'{1:032x}'/'result').write_bytes(b'changed')
        bad = run('audit-benchmark', self.left, 'test', '--against', self.right, '--json', database=False)
        self.assertEqual((bad.returncode, bad.stdout), (1, ''))
        self.assertIn(f'{1:032x}', bad.stderr)

    def test_rejects_changed_links_missing_fit_or_history(self):
        path = self.right/'products.json'
        original = path.read_bytes()
        for case in ('project', 'conflict', 'missing', 'external', 'unlinked'):
            inv = json.loads(original)
            if case == 'project':
                inv['project_id'] = 'e'*32
            elif case == 'conflict':
                inv['inputs'][f'{3:032x}']['data']['output'] = 'test'
            elif case == 'missing':
                del inv['inputs'][f'{16:032x}']['{recipe}']
            elif case == 'external':
                inv['inputs'][f'{14:032x}']['data']['run_id'] = 'a'*32
            else:
                inv['format'] = saved_products.FORMAT
                del inv['inputs']
            path.write_text(json.dumps(inv))
            with self.subTest(case=case), self.assertRaises(v1.Error):
                self.audit()

    def test_first_inventory_rechecked_after_second_copy(self):
        original = saved_products._verify_run

        def change(root, *args, **kwargs):
            original(root, *args, **kwargs)
            if root == self.right:
                with (self.left/'products.json').open('ab') as stream:
                    stream.write(b' ')

        with patch.object(saved_products, '_verify_run', change), self.assertRaises(v1.Error):
            self.audit()
