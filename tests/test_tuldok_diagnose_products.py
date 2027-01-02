"""An incomplete transfer can still contain fully traceable results."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import integrity, saved_products, v1


class DiagnoseProducts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data, self.fit, self.score, self.other = ids = [str(i)*32 for i in range(4)]
        rows = []
        links = {}
        names = ['datasets/shared', 'recipes/fit', 'benchmarks/test', 'recipes/other']
        for i, key in enumerate(ids):
            path = self.root/key
            path.mkdir()
            (path/'output').write_bytes(bytes([i]))
            rows.append(dict(reference=names[i], subject='fit' if i == 2 else '', run_id=key, adopted=False,
                             scratch=False, commit='a'*40, content_sha256=integrity.tree_digest(path)))
            links[key] = {} if not i else dict(source=dict(reference=names[i-1], run_id=ids[i-1], output=None))
        links[self.other] = dict(links[self.fit])
        self.meta = dict(project_id='d'*32, products=rows[::-1], inputs=links, format=saved_products.WITH_INPUTS)
        self.save()

    def save(self):
        (self.root/'products.json').write_text(json.dumps(self.meta))

    def cli(self, *flags):
        return run('verify-products', self.root, '--diagnose', *flags, database=False)

    def test_pinned_inventory_distinguishes_missing_runs_from_a_different_transfer(self):
        pin = hashlib.sha256((self.root/'products.json').read_bytes()).hexdigest()
        check = v1.diagnose_saved_products(self.root, expect=pin)
        self.assertTrue(check['complete'])
        self.assertEqual(check['inventory_sha256'], pin)
        spec = v1.capabilities()['offline_evidence']['diagnose_saved_products']
        self.assertEqual(spec['arguments']['required'], ['directory'])
        self.assertRegex(pin, spec['arguments']['properties']['expect']['pattern'])
        self.assertEqual(spec['optional_result_keys'], ['inventory_sha256'])
        flags = ('--expect-inventory', pin)
        self.assertIn(pin, self.cli(*flags).stdout)
        (self.root/self.fit/'output').unlink()
        (self.root/self.fit).rmdir()
        damaged = v1.diagnose_saved_products(self.root, expect=pin)
        self.assertFalse(damaged['complete'])
        self.assertEqual(damaged['inventory_sha256'], pin)
        reply = self.cli(*flags, '--json')
        self.assertEqual(reply.returncode, 3, reply.stderr)
        self.assertEqual(json.loads(reply.stdout), damaged)
        for extra in [('--expect-inventory', pin), ('--expect-inventory', '0'*64)]:
            reply = self.cli(*extra, *flags, '--json')
            self.assertNotEqual(reply.returncode, 0)
            self.assertFalse(reply.stdout)
        self.meta['products'].pop(2)
        del self.meta['inputs'][self.fit]
        self.save()
        reply = self.cli(*flags, '--json')
        self.assertEqual(reply.returncode, 1)
        self.assertIn('SHA-256', reply.stderr)
        self.assertFalse(reply.stdout)

    def test_refuse_wrong_inventory_before_interpreting_it(self):
        manifest = self.root/'products.json'
        pin = hashlib.sha256(manifest.read_bytes()).hexdigest()
        manifest.write_bytes(manifest.read_bytes()+b'\n')
        with patch.object(saved_products.documents, 'decode', side_effect=AssertionError), \
                patch.object(integrity, 'tree_digest', side_effect=AssertionError):
            for invalid in (pin, pin.upper(), '', True, 7, ['x']):
                with self.subTest(value=invalid), self.assertRaisesRegex(v1.Error, 'SHA-256'):
                    v1.diagnose_saved_products(self.root, expect=invalid)

    def test_pin_does_not_replace_final_recheck(self):
        manifest = self.root/'products.json'
        pin = hashlib.sha256(manifest.read_bytes()).hexdigest()
        read = saved_products._tree_conditions

        def edited(*args):
            states = read(*args)
            manifest.write_bytes(manifest.read_bytes()+b' ')
            return states

        with patch.object(saved_products, '_tree_conditions', edited), self.assertRaisesRegex(v1.Error, 'changed'):
            v1.diagnose_saved_products(self.root, expect=pin)

    def test_damage_and_downstream_impact(self):
        healthy = v1.diagnose_saved_products(self.root)
        spec = v1.capabilities()['offline_evidence']['diagnose_saved_products']
        self.assertEqual(spec['result_format'], healthy['format'])
        self.assertEqual(set(spec['result_keys']), set(healthy))
        self.assertTrue(healthy['complete'])
        self.assertEqual(self.cli().returncode, 0)
        (self.root/self.fit/'output').write_bytes(b'x')
        (self.root/self.other).rename(self.root/'unexpected')
        with patch.object(integrity, 'tree_digest', wraps=integrity.tree_digest) as digest:
            report = v1.diagnose_saved_products(self.root)
            self.assertEqual(digest.call_count, 3)
        self.assertFalse(report['complete'])
        self.assertEqual(report['unexpected_entries'], 1)
        rows = {row['run_id']: row for row in report['products']}
        self.assertEqual(rows[self.fit]['tree'], 'changed')
        self.assertEqual(rows[self.other]['tree'], 'missing')
        self.assertEqual(rows[self.score]['tree'], 'verified')
        self.assertEqual(rows[self.score]['blocked_by'], [self.fit])
        self.assertEqual(rows[self.data]['inputs'], 'verified')
        reply = self.cli('--json')
        self.assertEqual(reply.returncode, 3, reply.stderr)
        self.assertEqual(json.loads(reply.stdout), report)
        self.assertIn('benchmarks/test fit', self.cli().stdout)
        self.assertEqual(self.cli('--index').returncode, 2)
        with self.assertRaises(ValueError):
            saved_products.verify(self.root)

    def test_missing_history_and_outside_copy_never_match_by_name(self):
        self.meta['inputs'][self.score]['source']['run_id'] = 'e'*32
        self.meta['products'][0].update(scratch=True)
        self.meta['inputs'][self.other] = None
        self.save()
        other, score, fit, _ = v1.diagnose_saved_products(self.root)['products']
        self.assertEqual(other['inputs'], 'unavailable')
        self.assertEqual(score['blocked_by'], ['e'*32])
        self.assertEqual(fit['inputs'], 'verified')
        self.meta.pop('inputs')
        self.meta['format'] = saved_products.FORMAT
        self.save()
        report = v1.diagnose_saved_products(self.root)
        self.assertFalse(report['complete'])
        self.assertTrue(all(r['inputs'] == 'unavailable' for r in report['products']))

    def test_links_and_special_files_do_not_hide_other_faults(self):
        (self.root/self.fit/'output').unlink()
        os.mkfifo(self.root/self.fit/'output')
        (self.root/self.data).rename(self.root/'outside')
        (self.root/self.data).symlink_to(self.root/'outside')
        with patch.object(integrity.ReadAhead, '_unread', autospec=True, return_value=[]) as reads:
            other, score, fit, data = v1.diagnose_saved_products(self.root)['products']
            self.assertNotIn(str(self.root/self.data), [call.args[1] for call in reads.call_args_list])
        self.assertEqual([data['tree'], fit['tree']], ['unreadable', 'unreadable'])
        self.assertEqual([other['blocked_by'], score['blocked_by']], [[self.data], [self.fit]])

    def test_edit_at_end_of_read_ahead_blocks_the_shared_input_immediately(self):
        self.meta['products'].reverse()
        self.save()
        target = self.root / self.data / 'output'
        read = integrity.ReadAhead.__call__
        cache = integrity._FileDigests()
        self.addCleanup(cache.close)

        def edit(ahead):
            read(ahead)
            self.assertIsNotNone(cache.known(target, integrity._identity(target.stat())))
            target.write_bytes(b'x')
            os.utime(target, ns=(1, 1))

        with patch.object(integrity, '_files', cache), patch.object(integrity, 'PARALLEL_BYTES', 1), \
                patch.object(integrity.ReadAhead, '__call__', edit):
            report = v1.diagnose_saved_products(self.root)
            self.assertFalse(report['complete'])
            data, fit, score, other = report['products']
            self.assertEqual(data['tree'], 'unreadable')
            self.assertEqual([r['inputs'] for r in (fit, score, other)], ['incomplete']*3)
            self.assertEqual(score['blocked_by'], [self.fit])
        self.assertEqual(v1.diagnose_saved_products(self.root)['products'][0]['tree'], 'changed')

    def test_shared_input_and_propagation(self):
        (self.root/self.data/'output').unlink()
        other, score, fit, data = v1.diagnose_saved_products(self.root)['products']
        self.assertEqual(data['tree'], 'changed')
        self.assertEqual([r['inputs'] for r in (other, score, fit)], ['incomplete']*3)
        self.assertEqual(score['blocked_by'], [self.fit])

    def test_cycles_and_concurrent_edits_abort_report(self):
        original = integrity.tree_digest

        def change(*args, **kwargs):
            mutate()
            return original(*args, **kwargs)

        def edit():
            self.meta['project_id'] = 'c'*32
            self.save()

        for mutate in (edit, lambda: (self.root/'extra').touch()):
            with patch.object(integrity, 'tree_digest', change), self.assertRaisesRegex(v1.Error, 'changed'):
                v1.diagnose_saved_products(self.root)
        self.meta['inputs'][self.data] = self.meta['inputs'][self.score]
        self.save()
        result = self.cli('--json')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '')
        self.assertIn('cycle', result.stderr)

    def test_recovery_keeps_input_links_and_requires_matching_metadata(self):
        import hashlib
        import shutil

        with tempfile.TemporaryDirectory() as workspace:
            base = Path(workspace)
            peer, target = base/'other', base/'restored'
            pin = hashlib.sha256((self.root/'products.json').read_bytes()).hexdigest()
            v1.select_saved_products(self.root, peer, runs=[self.fit])
            shutil.rmtree(self.root/self.fit)
            with patch('os.sched_getaffinity', return_value={0}):
                result = v1.restore_products(self.root, target, recover_from=peer, expect_inventory=pin)
            self.assertEqual(result, self.meta)
            self.assertTrue(v1.diagnose_saved_products(target)['complete'])
            replacement = json.loads((peer/'products.json').read_bytes())
            replacement['inputs'][self.fit]['source']['run_id'] = 'e'*32
            (peer/'products.json').write_text(json.dumps(replacement))
            with self.assertRaisesRegex(v1.Error, 'Conflicting'):
                v1.restore_products(self.root, base/'refused', recover_from=peer, expect_inventory=pin)
            self.assertFalse((base/'refused').exists())
