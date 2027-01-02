"""An offline subset retains the identity and complete bytes of just the selected products."""
import errno
import hashlib
import json
import os
import threading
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

    def large_recipes(self):
        for i, row in enumerate(self.rows[:2]):
            root = self.root/row['run_id']
            (root/'empty'/'large').write_bytes(bytes([i])*integrity.CHUNK)
            row['content_sha256'] = integrity.tree_digest(root)
        self.manifest.write_text(json.dumps(self.inventory))

    def test_large_copies_overlap_and_are_verified_again_before_publication(self):
        self.large_recipes()
        both = threading.Barrier(2, timeout=5)
        copies = set()
        original = saved_products.copy_file

        def overlap(fd, name, path, size):
            if name == 'large':
                copies.add(threading.get_ident())
                both.wait()
            original(fd, name, path, size)

        with patch.object(os, 'sched_getaffinity', return_value={0, 1, 2}), \
                patch.object(saved_products, 'copy_file', overlap):
            result = v1.select_saved_products(self.root, self.out, recipes=True)
        self.assertEqual(len(copies), 2)
        self.assertEqual(result['products'], self.rows[:2])
        integrity._files.close()
        self.assertEqual(saved_products.verify(self.out), result)

    def test_small_destination_checked_while_dataset_copies_and_again_before_publication(self):
        # The first run holds the only background worker. The second has no large files.
        dataset = self.root/self.rows[0]['run_id']
        (dataset/'large').write_bytes(b'a'*integrity.CHUNK)
        self.rows[0]['content_sha256'] = integrity.tree_digest(dataset)
        self.manifest.write_text(json.dumps(self.inventory))
        field = self.out/self.rows[1]['run_id']/'.hidden'
        checked = threading.Event()
        copy = saved_products.copy_file
        read = integrity.file_digest

        def hold(fd, name, target, size):
            if name == 'large' and not checked.wait(5):
                raise AssertionError('Small file verification waited for the large transfer.')
            copy(fd, name, target, size)

        def change(path, **kwargs):
            digest = read(path, **kwargs)
            if Path(path) == field and not checked.is_set():
                info = field.stat()
                field.write_bytes(b'x')
                os.utime(field, ns=(info.st_atime_ns, info.st_mtime_ns))
                checked.set()
            return digest

        with (patch.object(os, 'sched_getaffinity', return_value={0, 1}),
              patch.object(saved_products, 'copy_file', hold),
              patch.object(integrity, 'file_digest', change),
              self.assertRaisesRegex(v1.Error, 'differs')):
            v1.select_saved_products(self.root, self.out, recipes=True)
        self.assertTrue(checked.is_set())
        self.assertFalse((self.out/'products.json').exists())

    def test_changed_destination_after_worker_read_cannot_publish(self):
        self.large_recipes()
        original = integrity.file_digest
        changed = []

        def mutate(path, **kwargs):
            digest = original(path, **kwargs)
            if not changed and Path(path).name == 'large' and threading.current_thread() is not threading.main_thread():
                changed.append(path)
                with open(path, 'r+b') as stream:
                    stream.write(b'bad')
            return digest

        with patch.object(os, 'sched_getaffinity', return_value={0, 1, 2}), \
                patch.object(integrity, 'file_digest', mutate), self.assertRaisesRegex(v1.Error, 'differs'):
            v1.select_saved_products(self.root, self.out, recipes=True)
        self.assertTrue(changed)
        self.assertFalse((self.out/'products.json').exists())

    def test_failed_parallel_copy_joins_workers_and_closes_directory_handles(self):
        self.large_recipes()
        original = saved_products.copy_file
        handles = []
        finished = threading.Event()

        def fail(fd, name, target, size):
            if name != 'large':
                return original(fd, name, target, size)
            handles.append(fd)
            if self.rows[0]['run_id'] in target.parts:
                raise OSError('copy interrupted')
            original(fd, name, target, size)
            finished.set()

        with patch.object(os, 'sched_getaffinity', return_value={0, 1, 2}), \
                patch.object(saved_products, 'copy_file', fail), self.assertRaisesRegex(v1.Error, 'copy interrupted'):
            v1.select_saved_products(self.root, self.out, recipes=True)
        self.assertTrue(finished.is_set())
        self.assertFalse((self.out/'products.json').exists())
        for fd in handles:
            with self.assertRaises(OSError):
                os.fstat(fd)

    def test_slow_first_transfer_does_not_hold_up_a_free_worker(self):
        self.large_recipes()
        original = saved_products.copy_file
        first = self.rows[0]['run_id']
        second = self.rows[1]['run_id']
        path = self.root/second
        (path/'third').write_bytes(b'x'*integrity.CHUNK)
        self.rows[1]['content_sha256'] = integrity.tree_digest(path)
        self.manifest.write_text(json.dumps(self.inventory))
        done = threading.Event()
        seen = []

        def hold(fd, name, target, size):
            if size >= integrity.CHUNK:
                if first in target.parts:
                    self.assertTrue(done.wait(5), 'A free worker never received the next file.')
                else:
                    seen.append(name)
                    if len(seen) == 2:
                        done.set()
            original(fd, name, target, size)

        with (patch.object(os, 'sched_getaffinity', return_value={0, 1, 2}),
              patch.object(saved_products, 'copy_file', hold)):
            result = v1.select_saved_products(self.root, self.out, recipes=True)
        self.assertEqual(saved_products.verify(self.out), result)

    def test_worker_start_failure_closes_handle_without_publishing(self):
        self.large_recipes()
        handles = []

        def fail(fn, fd, *args):
            handles.append(fd)
            raise RuntimeError('no threads')

        with (patch.object(os, 'sched_getaffinity', return_value={0, 1}),
              patch('concurrent.futures.ThreadPoolExecutor.submit', side_effect=fail),
              self.assertRaisesRegex(v1.Error, 'worker')):
            v1.select_saved_products(self.root, self.out, recipes=True)
        self.assertFalse((self.out/'products.json').exists())
        with self.assertRaises(OSError):
            os.fstat(handles[0])

    def test_one_cpu_and_zero_kernel_progress_use_serial_readback(self):
        self.large_recipes()
        with (patch.object(os, 'sched_getaffinity', return_value={0}),
              patch.object(os, 'copy_file_range', return_value=0),
              patch('concurrent.futures.ThreadPoolExecutor.submit', side_effect=AssertionError)):
            result = v1.select_saved_products(self.root, self.out, recipes=True)
        integrity._files.close()
        self.assertEqual(saved_products.verify(self.out), result)

    def test_short_kernel_transfer_can_fall_back_without_repeating_bytes(self):
        self.large_recipes()
        calls = []

        def short(source, target, count):
            calls.append(count)
            if len(calls) == 1:
                return os.write(target, os.read(source, 71))
            raise OSError(errno.EXDEV, 'cross-device')

        with patch.object(os, 'copy_file_range', short):
            result = v1.select_saved_products(self.root, self.out, runs=['recipes/right'])
        self.assertGreaterEqual(len(calls), 2)
        self.assertEqual(saved_products.verify(self.out), result)

    def test_disk_failure_during_kernel_transfer_cannot_publish(self):
        self.large_recipes()
        with patch.object(os, 'copy_file_range', side_effect=OSError(errno.ENOSPC, 'no space')), \
                self.assertRaisesRegex(v1.Error, 'no space'):
            v1.select_saved_products(self.root, self.out, runs=['recipes/right'])
        self.assertFalse((self.out/'products.json').exists())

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

    def linked(self):
        left, right, score, other = self.rows
        for row in (left, right):
            row.update(commit='a'*40, adopted=False, scratch=False)
        left.update(reference='datasets/shared')
        inputs = {}
        for row, source in ((left, None), (right, left), (score, right), (other, left)):
            inputs[row['run_id']] = {} if source is None else {
                'input': dict(reference=source['reference'], run_id=source['run_id'], output='weights')}
        self.inventory.update(format=saved_products.WITH_INPUTS, inputs=inputs)
        self.manifest.write_text(json.dumps(self.inventory))
        return [r['run_id'] for r in self.rows]

    def test_recover_original_format_without_implying_lineage(self):
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        peer = self.root.with_name('patch')
        v1.select_saved_products(self.root, peer, recipes=True)
        fit = self.rows[0]['run_id']
        (self.root/fit).rename(self.root.with_name('absent'))
        options = dict(recover_from=peer, expect_inventory=pin, runs=[fit])
        with self.assertRaisesRegex(v1.Error, 'lineage'):
            v1.select_saved_products(self.root, self.out, with_inputs=True, **options)
        self.assertFalse(self.out.exists())
        result = v1.select_saved_products(self.root, self.out, **options)
        self.assertEqual(result, dict(self.inventory, products=self.rows[:1]))
        self.assertEqual(saved_products.verify(self.out), result)

    def test_link_runs_never_ignores_recovery_arguments(self):
        result = run('select-products', self.root, '--link-runs', 'project', 'history', '--save-to', self.out,
                     '--recover-from', self.root, '--expect-inventory', '1'*64, database=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn('without recovery options', result.stderr)
        self.assertFalse(self.out.exists())

    def test_fill_missing_files_recovers_one_score_with_its_inputs(self):
        data, fit, score, other = self.linked()
        peer, clean, cli = [self.root.with_name(k) for k in ('peer', 'clean', 'cli')]
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        expected = v1.select_saved_products(self.root, clean, runs=[score], with_inputs=True)
        v1.select_saved_products(self.root, peer, runs=[fit, other])
        (self.root/fit/'.hidden').unlink()
        (peer/fit/'empty').rmdir()
        for source in (self.root, peer):
            (source/other/'.hidden').unlink()
            (source/other/'.hidden').symlink_to(self.manifest)
        options = dict(runs=[score], with_inputs=True, recover_from=peer, expect_inventory=pin)
        self.assertEqual(v1.select_saved_products(self.root, self.out, fill_missing_files=True, **options), expected)
        args = ['select-products', self.root, '--run', score, '--with-inputs', '--save-to', cli,
                '--recover-from', peer, '--expect-inventory', pin, '--fill-missing-files', '--json']
        result = run(*args, database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), expected)
        for folder in (self.out, cli):
            self.assertEqual(set(os.listdir(folder)), {'products.json', score, fit, data})
            self.assertEqual(v1.verify_saved_inputs(folder, score), v1.verify_saved_inputs(clean, score))

    def test_recover_one_chain_when_an_unrelated_run_is_missing(self):
        data, fit, score, other = self.linked()
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        peer = self.root.with_name('patch')
        original = self.root.with_name('original')
        expected = v1.select_saved_products(self.root, original, runs=[score], with_inputs=True)
        v1.select_saved_products(self.root, peer, runs=[fit])
        (self.root/fit/'.hidden').write_bytes(b'x')
        (self.root/other).rename(self.root.with_name('absent'))
        options = dict(recover_from=peer, expect_inventory=pin)
        with self.assertRaises(v1.Error):
            v1.restore_products(self.root, self.out, **options)
        with self.assertRaises(v1.Error):
            v1.select_saved_products(self.root, self.out, runs=[score], with_inputs=True)
        self.assertFalse(self.out.exists())
        self.assertEqual(v1.select_saved_products(self.root, self.out, runs=[score[:6]], with_inputs=True, **options),
                         expected)
        self.assertEqual((self.out/'products.json').read_bytes(), (original/'products.json').read_bytes())
        self.assertEqual(v1.verify_saved_inputs(self.out, score), v1.verify_saved_inputs(original, score))
        self.assertEqual(set(os.listdir(self.out)), {'products.json', score, fit, data})
        self.assertEqual((self.root/fit/'.hidden').read_bytes(), b'x')
        self.assertEqual(v1.capabilities()['select_saved_products']['recovery_arguments'],
                         ['recover_from', 'expect_inventory', 'fill_missing_files'])

    def test_recover_benchmark_without_touching_unselected_outputs(self):
        data, fit, score, other = self.linked()
        peer = self.root.with_name('patch')
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        v1.select_saved_products(self.root, peer, runs=[score])
        (self.root/score).rename(self.root.with_name('absent'))
        (self.root/fit/'.hidden').unlink()
        (self.root/fit/'.hidden').symlink_to(self.manifest)
        args = ['select-products', self.root, '--benchmark', 'test',
                '--recover-from', peer, '--expect-inventory', pin]
        for extra in (['--recover-from', peer], ['--expect-inventory', pin], ['--with-inputs']):
            failed = run(*args, '--save-to', self.out, *extra, database=False)
            self.assertNotEqual(failed.returncode, 0)
            self.assertFalse((self.out/'products.json').exists())
        result = run(*args, '--save-to', self.root.with_name('clean'), '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['products'], self.rows[2:])
        self.assertEqual(set(os.listdir(self.root.with_name('clean'))), {score, other, 'products.json'})

    def test_selected_recovery_refuses_missing_or_conflicting_evidence(self):
        data, fit, score, other = self.linked()
        peer = self.root.with_name('patch')
        v1.select_saved_products(self.root, peer, runs=[fit])
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        options = dict(recover_from=peer, expect_inventory=pin, runs=[score], with_inputs=True)
        for override in (dict(recover_from=None), dict(expect_inventory=None), dict(expect_inventory='a'*64),
                         dict(recover_from=False), dict(runs=[other, other]), dict(runs=[fit, 'abcdef'])):
            with self.subTest(override=override), self.assertRaises(v1.Error):
                v1.select_saved_products(self.root, self.out, **(options | override))
            self.assertFalse(self.out.exists())
        original = (peer/'products.json').read_bytes()
        conflict = json.loads(original)
        conflict['inputs'][fit]['input']['output'] = 'other'
        (peer/'products.json').write_text(json.dumps(conflict))
        with self.assertRaisesRegex(v1.Error, 'Conflicting'):
            v1.select_saved_products(self.root, self.out, **options)
        (peer/'products.json').write_bytes(original)
        (self.root/data).rename(self.root.with_name('absent'))
        with self.assertRaisesRegex(v1.Error, 'Neither transfer'):
            v1.select_saved_products(self.root, self.out, **options)
        self.assertFalse(self.out.exists())

    def test_recovery_checks_pin_before_decoding_and_rechecks_both_sources(self):
        data, fit, score, other = self.linked()
        peer = self.root.with_name('patch')
        v1.select_saved_products(self.root, peer, runs=[fit])
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        raw = self.manifest.read_bytes()
        self.manifest.write_bytes(b'broken')
        with self.assertRaisesRegex(v1.Error, 'SHA-256'):
            v1.restore_products(self.root, self.out, recover_from=peer, expect_inventory=pin)
        self.manifest.write_bytes(raw)
        copy = saved_products._copy_verified

        def change(*args):
            copy(*args)
            (peer/'products.json').write_bytes((peer/'products.json').read_bytes()+b' ')

        with patch.object(saved_products, '_copy_verified', change), self.assertRaisesRegex(v1.Error, 'changed'):
            v1.select_saved_products(self.root, self.out, recipes=True, recover_from=peer, expect_inventory=pin)
        self.assertFalse((self.out/'products.json').exists())

    def test_repeating_trace_never_silently_skips_the_first_run(self):
        _, _, first, second = self.linked()
        (self.root/first/'.hidden').write_bytes(b'wrong')
        result = run('verify-products', self.root, '--trace', first, '--trace', second, '--json', database=False)
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn(first, result.stderr)

    def test_trace_rechecks_bytes_but_validates_identical_graph_once_per_call(self):
        _, _, score, other = self.linked()
        with patch.object(saved_products.folder, 'read_relative',
                          wraps=saved_products.folder.read_relative) as read, \
                patch.object(saved_products, '_check_inputs', wraps=saved_products._check_inputs) as validate:
            first = v1.verify_saved_inputs_many(self.root, [other, score[:6]])
            first['products'][0]['inputs'].clear()
            again = v1.verify_saved_inputs_many(self.root, [other, score[:6]])
        self.assertTrue(again['products'][0]['inputs'])
        self.assertEqual(read.call_count, 4)
        self.assertEqual(validate.call_count, 2)

    def test_trace_refuses_changed_membership_even_with_identical_inventory(self):
        _, _, score, other = self.linked()
        verify = saved_products._verify_run

        def extra(*args, **kwargs):
            verify(*args, **kwargs)
            (self.root/'unexpected').touch()

        with patch.object(saved_products, '_verify_run', side_effect=extra), \
                self.assertRaisesRegex(v1.Error, 'directories'):
            v1.verify_saved_inputs_many(self.root, [other, score])

    def test_trace_revalidates_changed_bytes_including_cycles(self):
        shared, fit, score, other = self.linked()
        verify = saved_products._verify_run

        def cycle(*args, **kwargs):
            verify(*args, **kwargs)
            self.inventory['inputs'][shared]['back'] = dict(run_id=fit, reference='recipes/right', output=None)
            self.manifest.write_text(json.dumps(self.inventory))

        with patch.object(saved_products, '_verify_run', side_effect=cycle), \
                self.assertRaisesRegex(v1.Error, 'cycle'):
            v1.verify_saved_inputs_many(self.root, [score, other])

    def test_bulk_lookups_index_once_and_keep_ambiguous_ids_and_references(self):
        scans = []

        class Rows(list):
            def __iter__(self):
                scans.append(1)
                return super().__iter__()

        rows = Rows(dict(run_id=f'{i:032x}', reference='benchmarks/test') for i in range(256))
        rows[0]['reference'] = 'recipes/one'
        inventory = dict(project_id='a'*32, products=rows)
        selections = ['recipes/one', *(row['run_id'] for row in rows[1:])]
        matches = list(saved_products._matches(inventory, selections))
        self.assertEqual(len(scans), 1)
        self.assertEqual([m['run_id'] for m in matches], [r['run_id'] for r in rows])
        for invalid in ('000000', 'benchmarks/test', 'ffffff', '00000', 'recipes/zero'):
            with self.subTest(invalid), self.assertRaises(ValueError):
                list(saved_products._matches(inventory, [selections[-1], invalid]))

    def test_select_benchmark_copies_all_subjects_and_deduplicates_inputs(self):
        shared, fit, score, other = self.linked()
        self.rows[2], self.rows[3] = self.rows[3], self.rows[2]
        self.manifest.write_text(json.dumps(self.inventory))
        expected = v1.verify_saved_benchmark_inputs(self.root, 'test')
        result = run('select-products', self.root, '--benchmark', 'test', '--with-inputs', '--save-to',
                     self.out, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        inventory = json.loads(result.stdout)
        self.assertEqual([r['run_id'] for r in inventory['products']], [other, score, shared, fit])
        self.assertEqual(inventory, saved_products.verify(self.out))
        self.assertEqual(expected, v1.verify_saved_benchmark_inputs(self.out, 'test'))
        explicit = self.out.with_name('explicit')
        v1.select_saved_products(self.root, explicit, runs=[other, score], with_inputs=True)
        self.assertEqual((explicit/'products.json').read_bytes(), (self.out/'products.json').read_bytes())
        self.assertIn('--benchmark', v1.capabilities()['select_saved_products']['cli'])

    def test_select_benchmark_only_copies_matching_saved_outputs(self):
        _, _, score, other = self.linked()
        self.rows[-1]['reference'] = 'benchmarks/test-longer'
        self.manifest.write_text(json.dumps(self.inventory))
        (self.root/other/'.hidden').write_bytes(b'changed')
        result = v1.select_saved_products(self.root, self.out, benchmark='benchmarks/test')
        self.assertEqual([r['run_id'] for r in result['products']], [score])
        self.assertEqual(set(result['inputs']), {score})
        self.assertEqual({p.name for p in self.out.iterdir()}, {score, 'products.json'})
        with self.assertRaises(v1.Error):
            v1.verify_saved_benchmark_inputs(self.out, 'test')

    def test_select_benchmark_refuses_bad_requests_and_damaged_selections(self):
        for name in ('', 'missing', 'test/other', 'recipes/test', True, ['test']):
            with self.subTest(name=name), self.assertRaises(v1.Error):
                v1.select_saved_products(self.root, self.out, benchmark=name)
        for extra in (dict(recipes=True), dict(runs=[]), dict(with_inputs=True)):
            with self.assertRaises(v1.Error):
                v1.select_saved_products(self.root, self.out, benchmark='test', **extra)
        for options in (('--run', 'benchmarks/test'), ('--benchmark', 'test', '--benchmark', 'test'),
                        ('--benchmark', 'test', '--recipes')):
            failed = run('select-products', self.root, *options, '--save-to', self.out, database=False)
            self.assertNotEqual(failed.returncode, 0)
            self.assertFalse(self.out.exists())
        (self.root/self.rows[-1]['run_id']/'.hidden').write_bytes(b'changed')
        with self.assertRaisesRegex(v1.Error, "Incomplete copy"):
            v1.select_saved_products(self.root, self.out, benchmark='test')
        self.assertFalse((self.out/"products.json").exists())

    def test_trace_benchmark_offline_in_inventory_order(self):
        _, _, score, other = self.linked()
        expected = v1.verify_saved_inputs_many(self.root, [score, other])
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        spec = v1.capabilities()['offline_evidence']['verify_saved_benchmark_inputs']
        self.assertEqual(set(spec['result_keys']), set(expected))
        self.assertEqual(spec['arguments']['required'], ['directory', 'benchmark'])
        self.assertIn('expect', spec['arguments']['properties'])
        self.assertEqual(v1.verify_saved_benchmark_inputs(self.root, 'test', expect=pin), expected)
        args = ('verify-products', self.root, '--trace-benchmark', 'test', '--expect-inventory', pin, '--json')
        self.assertEqual(json.loads(run(*args, database=False).stdout), expected)
        self.manifest.write_bytes(self.manifest.read_bytes() + b'\n')
        with patch.object(integrity, 'tree_digest') as walk:
            with self.assertRaisesRegex(v1.Error, 'digest'):
                v1.verify_saved_benchmark_inputs(self.root, 'test', expect=pin)
            walk.assert_not_called()
        result = run(*args, database=False)
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('digest', result.stderr)
        self.assertEqual(v1.verify_saved_benchmark_inputs(self.root, 'test'), expected)
        self.assertNotEqual(run('verify-products', self.root, '--expect-inventory', pin,
                                database=False).returncode, 0)

    def test_trace_one_benchmark_excludes_unrelated_outputs_and_refuses_missing_or_large_panels(self):
        _, _, score, other = self.linked()
        self.rows[-1]['reference'] = 'benchmarks/unused'
        self.manifest.write_text(json.dumps(self.inventory))
        (self.root/other/'.hidden').write_bytes(b'changed')
        report = v1.verify_saved_benchmark_inputs(self.root, 'test')
        self.assertEqual(report['roots'], [score])
        self.assertNotIn(other, [row['run_id'] for row in report['products']])
        for invalid in ('unused', 'missing', '../test', None, False):
            with self.subTest(invalid), self.assertRaises(v1.Error):
                v1.verify_saved_benchmark_inputs(self.root, invalid)
        many = dict(products=[dict(self.rows[2], run_id=f'{i:032x}') for i in range(257)])
        with patch.object(saved_products, '_inventory', return_value=many), self.assertRaisesRegex(v1.Error, '256'):
            v1.verify_saved_benchmark_inputs(self.root, 'test')

    def test_trace_benchmark_rechecks_pin_even_if_only_formatting_changes(self):
        self.linked()
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        verify = saved_products._verify_run

        def reformat(*args, **kwargs):
            verify(*args, **kwargs)
            self.manifest.write_text(json.dumps(self.inventory, indent=2))

        with patch.object(saved_products, '_verify_run', side_effect=reformat), self.assertRaisesRegex(v1.Error, 'digest'):
            v1.verify_saved_benchmark_inputs(self.root, 'test', expect=pin)

    def test_shared_graph_verified_once_and_copy_keeps_nested_inputs(self):
        shared, fit, score, other = self.linked()
        with patch.object(integrity, 'tree_digest', wraps=integrity.tree_digest) as walk:
            report = v1.verify_saved_inputs_many(self.root, [other[:6], score])
        self.assertEqual(report['roots'], [other, score])
        self.assertEqual([r['run_id'] for r in report['products']], [other, score, shared, fit])
        self.assertEqual(walk.call_count, 4)
        spec = v1.capabilities()['offline_evidence']['verify_saved_inputs_many']
        self.assertEqual(set(report), set(spec['result_keys']))
        self.assertEqual(report['format'], spec['result_format'])
        args = ('verify-products', self.root, '--trace', other[:6], '--trace', score)
        self.assertEqual(json.loads(run(*args, '--json', database=False).stdout), report)
        self.assertIn(other, run(*args, database=False).stdout)

        (self.root/other/'.hidden').write_bytes(b'skip this one')
        narrow = v1.verify_saved_inputs_many(self.root, [score])
        with self.assertRaisesRegex(v1.Error, other):
            v1.verify_saved_inputs_many(self.root, [score, other])
        result = run('select-products', self.root, '--run', score, '--with-inputs',
                     '--save-to', self.out, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        moved = self.out.rename(self.out.with_name('moved'))
        self.assertEqual([r['run_id'] for r in json.loads(result.stdout)['products']], [score, fit, shared])
        self.assertEqual(v1.verify_saved_inputs_many(moved, [score]), narrow)
        self.assertEqual({p.name for p in moved.iterdir()}, {fit, score, shared, 'products.json'})
        recipes = v1.select_saved_products(self.root, self.out, recipes=True, with_inputs=True)
        self.assertEqual([r['run_id'] for r in recipes['products']], [fit, shared])
        self.assertEqual(saved_products.verify(self.out), recipes)

    def test_require_distinct_bounded_roots_and_available_history(self):
        with self.assertRaisesRegex(v1.Error, 'with-lineage'):
            v1.select_saved_products(self.root, self.out, recipes=True, with_inputs=True)
        shared, fit, score, other = self.linked()
        aliases = [shared[:6], 'datasets/shared']
        for bad in (None, score, [], [None], [other] * 257, aliases, [score, score], ['benchmarks/test']):
            with self.subTest(bad=bad), self.assertRaises(v1.Error):
                v1.verify_saved_inputs_many(self.root, bad)
        for flag, runs in ((1, [other]), (True, aliases)):
            with self.assertRaises(v1.Error):
                v1.select_saved_products(self.root, self.out, runs=runs, with_inputs=flag)
        self.rows[1].update(scratch=True, commit='')
        self.inventory['inputs'][fit] = None
        self.manifest.write_text(json.dumps(self.inventory))
        with self.assertRaisesRegex(v1.Error, 'unavailable'):
            v1.verify_saved_inputs_many(self.root, (other, score))
        with self.assertRaisesRegex(v1.Error, 'unavailable'):
            v1.select_saved_products(self.root, self.out, recipes=True, with_inputs=True)
        self.assertFalse(self.out.exists())

    def test_last_root_requires_exact_fit_before_opening_any_tree(self):
        shared, fit, score, other = self.linked()
        v1.select_saved_products(self.root, self.out, runs=[other, shared, score])
        copy = self.out.with_name('retry')
        with patch.object(integrity, 'tree_digest') as walk:
            with self.assertRaisesRegex(v1.Error, fit):
                v1.verify_saved_inputs_many(self.out, [other, score])
            with self.assertRaisesRegex(v1.Error, fit):
                v1.select_saved_products(self.out, copy, runs=[other, score], with_inputs=True)
            walk.assert_not_called()
        self.assertFalse(copy.exists())

    def test_linked_directory_refused_before_read_ahead(self):
        shared, fit, score, other = self.linked()
        original = (self.root/fit).rename(self.root.with_name('linked'))
        (self.root/fit).symlink_to(original, target_is_directory=True)
        with patch.object(integrity.ReadAhead, '_unread') as read:
            with self.assertRaisesRegex(v1.Error, fit):
                v1.verify_saved_inputs_many(self.root, [other, score])
            read.assert_not_called()

    def test_changed_manifest_or_upstream_bytes_prevent_success(self):
        shared, fit, score, other = self.linked()
        changed = dict(self.inventory, project_id='b'*32)
        with patch.object(saved_products, '_inventory', side_effect=[self.inventory, changed]):
            with self.assertRaisesRegex(v1.Error, 'changed'):
                v1.verify_saved_inputs_many(self.root, [other, score])
        (self.root/shared/'.hidden').write_bytes(b'x')
        with self.assertRaisesRegex(v1.Error, shared):
            v1.select_saved_products(self.root, self.out, runs=[score, other], with_inputs=True)
        self.assertFalse((self.out/'products.json').exists())
