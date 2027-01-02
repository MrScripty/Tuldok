"""Run products survive moving the copy and removing the run store."""
import errno
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_adoption import AdoptionCase
from test_tuldok_project_cli import run
from test_tuldok_project_weights import packed, safetensors
from tuldok_project import adoption, builds, folder, integrity, saved_products, v1, workspace


class SaveFromProject(AdoptionCase):
    def saved_fit(self):
        self.assertTrue(self.build('recipes/fit-a')['ok'])
        target = self.temporary / 'saved-fit'
        result = run('products', self.folder, 'recipes/fit-a', '--save-to', target)
        self.assertEqual(result.returncode, 0, result.stderr)
        return target, self.products('recipes/fit-a')[0]['run_id']

    def test_take_one_saved_file_by_reference_or_run_and_keep_its_origin(self):
        target, original = self.saved_fit()
        args = ('adopt', self.folder, '--from-products', target, '--take')
        rest = ('weights.json', 'recipes/fit-b', 'weights.json')
        preview = run(*args, 'recipes/fit-a', *rest, '--dry-run', '--json')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        row = json.loads(preview.stdout)['entries'][0]
        self.assertEqual(row['saved_product']['run_id'], original)
        self.assertEqual(row['files'][0]['how'], 'copy')
        self.assertFalse(self.products('recipes/fit-b'))
        result = run(*args, original[:12], *rest, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        entry = json.loads(result.stdout)['entries'][0]
        self.assertEqual(entry['saved_product'], row['saved_product'])
        self.assertIn(original, self.runs('recipes/fit-b')[0]['problem'])
        self.assertIn(row['saved_product']['content_sha256'], entry['note'])
        weights = Path(entry['directory']) / 'weights.json'
        source = target / original / 'weights.json'
        self.assertFalse(source.samefile(weights))
        self.assertEqual(source.read_bytes(), weights.read_bytes())
        source.unlink()
        self.assertTrue(weights.is_file())

    def test_copy_multiple_shards_from_one_saved_run_and_recheck_links(self):
        self.edit('recipes/fit-a', lambda doc: doc['run']['outputs']['weights'].update(path='shards'))
        ref = 'recipes/fit-a'
        files = {'shards/first': str(self.weights), 'shards/sub/last': str(self.numbers)}
        first = self.adopt(dict(reference=ref, files=files), copy=True)['entries'][0]['run_id']
        target = self.temporary / 'saved'
        self.assertEqual(run('products', self.folder, ref, '--save-to', target).returncode, 0)
        choices = [(ref, path, ref, path) for path in files]
        args = [v for pick in choices for v in ('--take', *pick)]
        result = run('adopt', self.folder, '--from-products', target, *args, '--replace', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        row = json.loads(result.stdout)['entries'][0]
        self.assertTrue(row['saved_product']['adopted'])
        with self.opened() as project:
            models = workspace.project_map(project)['models']
        origin = next(m for m in models if m['reference'] == ref)['saved_origin']
        self.assertEqual(origin, dict(row['saved_product'], file_count=2, import_run_id=row['run_id']))
        for key, path in files.items():
            self.assertEqual((Path(row['directory']) / key).read_bytes(), Path(path).read_bytes())
        saved = adoption.saved_manifest(target, choices)
        with self.opened() as project:
            plan = adoption.make_saved_plan(project, saved, replace=True)
            directory = target / first / 'shards/sub'
            moved = directory.rename(directory.with_name('replaced'))
            directory.symlink_to(moved, target_is_directory=True)
            with self.assertRaises(adoption.AdoptionError):
                adoption.adopt(project, plan)
        self.assertEqual(self.products(ref)[0]['run_id'], row['run_id'])

    def test_map_tracks_import_identity_across_replacement_without_reading_the_source(self):
        target, original = self.saved_fit()
        ref = 'recipes/fit-b'
        saved = adoption.saved_manifest(target, [(original, 'weights.json', ref, 'weights.json')])
        with self.opened() as project:
            plan = adoption.make_saved_plan(project, saved)
            before = workspace.opening(project, 'map', known_view='')
            row = adoption.adopt(project, plan)['entries'][0]
        target.rename(self.temporary / 'moved')
        expected = dict(row['saved_product'], file_count=1, import_run_id=row['run_id'])
        with self.opened() as project:
            after = workspace.opening(project, 'map', known_view=before['view_key'])
            models = {m['reference']: m for m in after['map']['models']}
            self.assertEqual(models[ref]['saved_origin'], expected)
            self.assertNotIn('saved_origin', models['recipes/fit-a'])
            self.assertNotIn(str(target), json.dumps(after['map']))
            self.assertNotIn('map', workspace.opening(project, 'map', known_view=after['view_key']))
        # An ordinary adoption with the same free-text note is not an import receipt.
        self.adopt(dict(reference=ref, note=row['note'], files={'weights.json': str(self.weights)}),
                   replace=True, copy=True)
        with self.opened() as project:
            changed = workspace.opening(project, 'map', known_view=after['view_key'])
            self.assertTrue(all('saved_origin' not in m for m in changed['map']['models']))
            old = builds.run_details(project, row['run_id'])['product']
            self.assertFalse(old['current'])
            self.assertEqual(old['saved_origin'], expected)

    def test_saved_selection_rejects_malformed_entries_and_changed_siblings_before_adopting(self):
        target, original = self.saved_fit()
        args = ('adopt', self.folder, '--from-products', target)
        take = ('--take', 'recipes/fit-a', 'weights.json', 'recipes/fit-b', 'weights.json')
        for change in [(), take + take, ('--take', original, '../products.json', *take[-2:]),
                       take + ('--take', original, 'missing', 'recipes/fit-a', 'weights.json')]:
            with self.subTest(change=change):
                self.assertNotEqual(run(*args, *change).returncode, 0)
        sibling = target / original / 'unrelated'
        sibling.write_bytes(b'added')
        self.assertEqual(run(*args, *take).returncode, 1)
        sibling.unlink()
        sibling.symlink_to(self.weights)
        self.assertEqual(run(*args, *take).returncode, 1)
        self.assertFalse(self.products('recipes/fit-b'))

    def test_saved_file_change_after_verification_cannot_replace_a_current_product(self):
        target, original = self.saved_fit()
        choices = [(original, 'weights.json', 'recipes/fit-a', 'weights.json')]
        saved = adoption.saved_manifest(target, choices)
        source = target / original / 'weights.json'
        with self.opened() as project:
            plan = adoption.make_saved_plan(project, saved, replace=True)
            source.write_bytes(b'x' * source.stat().st_size)
            with self.assertRaises(adoption.AdoptionError):
                adoption.adopt(project, plan)
        self.assertEqual(self.products('recipes/fit-a')[0]['run_id'], original)
        self.assertEqual(len(self.runs('recipes/fit-a')), 1)

    def test_save_explains_why_benchmark_results_from_adopted_inputs_remain_local(self):
        self.adopt(self.numbers_entry(), copy=True)
        self.assertTrue(self.build('benchmarks/score')['ok'])
        saved = run('save', self.folder)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertNotIn('Nothing to save', saved.stdout)
        self.assertIn('benchmarks/score', saved.stdout)
        self.assertIn('products --save-to', saved.stdout)
        report = json.loads(run('save', self.folder, '--json').stdout)
        self.assertEqual(report['results_held'], {'score': 'unverified-inputs'})
        self.assertFalse((self.folder / 'results/score.csv').exists())

    def test_live_comparison_matches_two_moved_saves_after_replacement(self):
        path = 'model.safetensors'
        self.edit('recipes/fit-a', lambda doc: doc['run'].update(outputs=dict(model=dict(path=path, role='weights'))))
        sides = []
        for version in (1, 2):
            source = self.old / f'v{version}.safetensors'
            source.write_bytes(safetensors([('body.weight', 'F32', [2], packed('F32', [version, 0]))]))
            entry = dict(reference='recipes/fit-a', files={path: str(source)})
            made = self.adopt(entry, replace=True, copy=True)
            target = self.temporary / f'save-{version}'
            saved = run('products', self.folder, 'recipes/fit-a', '--save-to', target)
            self.assertEqual(saved.returncode, 0, saved.stderr)
            sides.append((made['entries'][0]['run_id'], target.rename(self.temporary / f'moved-{version}')))
        (baseline, first), (candidate, second) = sides
        args = candidate, path, baseline, path
        live = v1.compare_weights(self.folder, *args)
        offline = run('compare-saved-weights', second, *args, '--other-directory', first, '--json', database=False)
        self.assertEqual(offline.returncode, 0, offline.stderr)
        report = json.loads(offline.stdout)
        self.assertTrue(report.pop('saved_products')['candidate']['adopted'])
        self.assertEqual(report, live)
        self.assertEqual(report['total']['difference_norm'], 1)
        exact = v1.compare_weights(self.folder, *args, engine='exact')
        self.assertFalse(exact['total']['identical'])
        offline = run('compare-saved-weights', second, *args, '--other-directory', first,
                      '--engine', 'exact', '--json', database=False)
        self.assertEqual(offline.returncode, 4, offline.stderr)
        report = json.loads(offline.stdout)
        self.assertEqual(report.pop('saved_products')['baseline']['run_id'], baseline)
        self.assertEqual(report, exact)
        self.assertEqual(v1.capabilities()['saved_weight_scan']['exact_format'], exact['format'])

    def test_guide_follows_recorded_inputs(self):
        self.assertTrue(self.build('benchmarks/score')['ok'])
        target = self.temporary / 'outputs'
        result = run('products', self.folder, '--with-lineage')
        self.assertEqual(result.returncode, 2)
        self.assertIn('--save-to', result.stderr)
        result = run('products', self.folder, '--with-lineage', '--save-to', target, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        report = saved_products.verify(target)
        self.assertEqual(report, json.loads(result.stdout))
        self.assertEqual(report['format'], 'tuldok_saved_products_v2')
        ids = {(r['reference'], r['subject']): r['run_id'] for r in report['products']}
        score = ids['benchmarks/score', 'fit-a']
        fit = ids['recipes/fit-a', '']
        data = ids['datasets/numbers', '']
        self.assertEqual(report['inputs'][score]['{recipe}'],
                         dict(run_id=fit, reference='recipes/fit-a', output=None))
        self.assertIn(data, {e['run_id'] for e in report['inputs'][fit].values()})
        self.assertEqual(report['inputs'][data], {})
        sub = self.temporary / 'selected'
        kept = saved_products.select(target, sub, runs=[score])
        self.assertEqual(kept['inputs'], {score: report['inputs'][score]})
        result = run('verify-products', sub, '--index', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        page = sub.with_suffix('.html').read_text()
        self.assertIn('outside this copy', page)
        self.assertIn(fit, page)
        self.assertNotIn(f'href="#run-{fit}"', page)
        self.assertNotIn(str(self.temporary), page)

    def trace_export(self):
        self.assertTrue(self.build('benchmarks/score')['ok'])
        target = self.temporary / 'outputs'
        result = run('products', self.folder, '--with-lineage', '--save-to', target, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        inventory = json.loads(result.stdout)
        by_ref = {(r['reference'], r['subject']): r for r in inventory['products']}
        score = by_ref['benchmarks/score', 'fit-a']
        fit = by_ref['recipes/fit-a', '']
        data = by_ref['datasets/numbers', '']
        other = by_ref['benchmarks/score', 'zero']
        return target, inventory, score, fit, data, other

    def test_benchmark_uses_original_producers_even_after_the_dataset_changes(self):
        complete, _, _, _, data, _ = self.trace_export()
        expected = v1.select_saved_products(complete, self.temporary/'subset', benchmark='score', with_inputs=True)
        self.write_code('make_data.py', (self.code / 'make_data.py').read_text() + '# changed\n')
        self.commit('Rebuild only the dataset.')
        self.assertTrue(self.build('datasets/numbers')['ok'])
        before = self.products()
        self.assertNotIn(data['run_id'], [p['run_id'] for p in before])
        args = ('products', self.folder, 'benchmarks/score', '--with-inputs', '--json')
        preview = run(*args)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual([p['run_id'] for p in json.loads(preview.stdout)],
                         [p['run_id'] for p in expected['products']])
        target = self.temporary/'direct'
        done = run(*args, '--save-to', target)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(saved_products.verify(target), expected)
        self.assertEqual((target/'products.json').read_bytes(), (self.temporary/'subset/products.json').read_bytes())
        self.assertEqual(v1.save_benchmark_products(self.folder, 'score', self.temporary/'python'), expected)
        self.assertEqual(self.products(), before)
        self.assertEqual(len(expected['products']), 4)

    def test_matching_benchmark_uses_shared_inputs_once_and_refuses_incomplete_chains(self):
        complete, _, _, _, data, _ = self.trace_export()
        expected = v1.select_saved_products(complete, self.temporary/'subset', benchmark='score', with_inputs=True)
        target = self.temporary/'panel'
        preview = run('products', self.folder, 'benchmarks/score', '--matching', '--with-inputs')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn(data['run_id'], preview.stdout)
        done = run('products', self.folder, 'benchmarks/score', '--matching', '--with-inputs', '--save-to', target)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(saved_products.verify(target), expected)
        refused = self.temporary/'missing'
        with patch('tuldok_project.run_lineage.MAX_RUNS', 2), self.assertRaisesRegex(v1.Error, 'exceeds'):
            v1.save_benchmark_products(self.folder, 'score', refused)
        for name in ('', 'datasets/numbers', None):
            with self.assertRaises(v1.Error):
                v1.save_benchmark_products(self.folder, name, refused)
        source = self.home/self.project_id/'runs'/data['run_id']/'output'
        source.chmod(0o700)
        (source/'damage').touch()
        with self.assertRaisesRegex(v1.Error, data['run_id']):
            v1.save_benchmark_products(self.folder, 'score', refused)
        self.assertFalse((refused/'products.json').exists())

    def test_save_an_earlier_score_with_its_original_fit_and_dataset(self):
        _, inventory, score, fit, data, _ = self.trace_export()
        self.write_code('make_data.py', (self.code / 'make_data.py').read_text() + '# changed\n')
        self.commit('Rebuild the whole panel.')
        self.assertTrue(self.build('benchmarks/score')['ok'])
        before = self.products()
        expected = [score, fit, data]
        ids = [p['run_id'] for p in expected]
        self.assertFalse(set(ids).intersection(p['run_id'] for p in before))
        args = ('products', self.folder, '--from-run', ids[0][:12], '--with-inputs', '--json')
        preview = run(*args)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        preview_ids = [p['run_id'] for p in json.loads(preview.stdout)]
        self.assertEqual(preview_ids[0], ids[0])
        self.assertCountEqual(preview_ids, ids)
        target = self.temporary / 'earlier'
        result = run(*args, '--save-to', target)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = saved_products.verify(target)
        self.assertEqual(json.loads(result.stdout), saved)
        self.assertCountEqual(saved['products'], expected)
        self.assertEqual([p['run_id'] for p in saved['products']], preview_ids)
        self.assertEqual(saved['inputs'], {rid: inventory['inputs'][rid] for rid in ids})
        self.assertEqual(v1.save_run_products(self.folder, ids[0], self.temporary/'python',
                                              with_inputs=True), saved)
        direct = v1.save_run_products(self.folder, ids[1], self.temporary/'fit', with_lineage=True)
        self.assertEqual(direct['products'], [fit])
        self.assertEqual(direct['inputs'], {ids[1]: inventory['inputs'][ids[1]]})
        self.assertEqual(self.products(), before)
        self.assertEqual(v1.capabilities()['run_export']['python'], 'save_run_products')
        # Damage an earlier input only. The newer dataset must never stand in for it.
        original = self.home / self.project_id / 'runs' / ids[2] / 'output'
        original.chmod(0o700)
        (original / 'damage').touch()
        refused = self.temporary/'refused'
        with self.assertRaisesRegex(v1.Error, ids[2]):
            v1.save_run_products(self.folder, ids[0], refused, with_inputs=True)
        self.assertFalse((refused/'products.json').exists())

    def test_incomplete_input_history_prevents_a_pinned_export(self):
        _, _, score, _, data, _ = self.trace_export()
        target = self.temporary / 'incomplete'
        rid = score['run_id']
        with patch('tuldok_project.run_lineage.MAX_RUNS', 2), self.assertRaisesRegex(v1.Error, 'exceeds'):
            v1.save_run_products(self.folder, rid, target, with_inputs=True)
        self.assertFalse(target.exists())
        products = builds._products

        def missing_data(*args, **kwargs):
            return [p for p in products(*args, **kwargs) if p['run_id'] != data['run_id']]

        with patch.object(builds, '_products', missing_data), self.assertRaisesRegex(v1.Error, data['run_id']):
            v1.save_run_products(self.folder, rid, target, with_inputs=True)
        self.assertFalse(target.exists())

    def test_pinned_export_never_guesses_a_run_or_combines_selectors(self):
        pair = self.adopt(self.numbers_entry(), copy=True)
        rid = pair['entries'][0]['run_id']
        target = self.temporary/'adopted'
        saved = v1.save_run_products(self.folder, rid, target)
        self.assertTrue(saved['products'][0]['adopted'])
        for options in (dict(with_inputs=True), dict(with_inputs=1), dict(with_lineage='yes')):
            with self.subTest(options=options), self.assertRaises(v1.Error):
                v1.save_run_products(self.folder, rid, self.temporary/'refused', **options)
        for extra in (['--matching'], ['--from-plan', rid], ['--from-run', rid], ['datasets/numbers']):
            result = run('products', self.folder, *extra, '--from-run', rid, '--json')
            self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(run('products', self.folder, '--with-inputs').returncode, 2)
        for bad in ('', None, rid[:4], '0'*32):
            with self.subTest(bad=bad), self.assertRaises(v1.Error):
                v1.save_run_products(self.folder, bad, self.temporary/'refused')
        self.assertFalse((self.temporary/'refused').exists())

    def test_recovered_links_match_live_export_after_store_becomes_unavailable(self):
        target, expected, *_ = self.trace_export()
        old, history, linked = (self.temporary / name for name in ('v1-copy', 'runs.json', 'v2-linked'))
        export = run('products', self.folder, '--save-to', old)
        self.assertEqual(export.returncode, 0, export.stderr)
        records = run('runs', self.folder, '--json')
        self.assertEqual(records.returncode, 0, records.stderr)
        history.write_text(records.stdout)
        with patch('psycopg.connect', side_effect=AssertionError):
            report = v1.link_saved_runs(self.folder, old, history, linked)
        self.assertEqual(report['inventory'], expected)
        self.assertEqual((target/'products.json').read_bytes(), (linked/'products.json').read_bytes())

    def test_trace_checks_each_reachable_tree_once(self):
        target, inventory, score, fit, data, other = self.trace_export()
        (target/other['run_id']/'extra').touch()
        root = score['run_id']
        with patch.object(integrity, 'tree_digest', wraps=integrity.tree_digest) as walk:
            report = v1.verify_saved_inputs(target, root[:12])
        self.assertEqual(walk.call_count, 3)
        spec = v1.capabilities()['offline_evidence']['verify_saved_inputs']
        self.assertEqual(set(report), set(spec['result_keys']))
        self.assertEqual(report['format'], spec['result_format'])
        self.assertEqual(report['root'], root)
        self.assertEqual(report['project_id'], inventory['project_id'])
        self.assertEqual(report['products'][0]['run_id'], root)
        self.assertCountEqual(report['products'], [
            dict(item, inputs=inventory['inputs'][item['run_id']]) for item in (score, fit, data)])
        args = ('verify-products', target, '--trace', root)
        self.assertEqual(json.loads(run(*args, '--json', database=False).stdout), report)
        text = run(*args, database=False).stdout
        for value in ('{recipe}', fit['run_id'], data['run_id'], 'recipes/fit-a', score['commit']):
            self.assertIn(value, text)
        self.assertNotIn(other['run_id'], text)
        self.assertEqual(run(*args, '--index', database=False).returncode, 2)
        with self.assertRaisesRegex(v1.Error, 'Ambiguous'):
            v1.verify_saved_inputs(target, 'benchmarks/score')
        with self.assertRaisesRegex(v1.Error, other['run_id']):
            v1.verify_saved_inputs(target, other['run_id'])
        weights = target/fit['run_id']/'weights.json'
        raw = weights.read_bytes()
        weights.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        result = run(*args, '--json', database=False)
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn(fit['run_id'], result.stderr)

    def test_trace_rejects_incomplete_changed_and_inconsistent_history(self):
        target, inventory, score, fit, data, _ = self.trace_export()
        root = score['run_id']
        missing = self.temporary / 'partial'
        saved_products.select(target, missing, runs=[root, fit['run_id']])
        with self.assertRaisesRegex(v1.Error, data['run_id']):
            v1.verify_saved_inputs(missing, root)
        unexpected = dict(inventory, project_id='f'*32)
        with patch.object(saved_products, '_inventory', side_effect=[inventory, unexpected]):
            with self.assertRaisesRegex(v1.Error, 'changed'):
                v1.verify_saved_inputs(target, root)
        # The included fit has the right recipe but a different run ID.
        subject = inventory['inputs'][root]['{recipe}']
        subject['run_id'] = 'a'*32
        (target/'products.json').write_text(json.dumps(inventory))
        with self.assertRaisesRegex(v1.Error, subject['run_id']):
            v1.verify_saved_inputs(target, root)
        subject['run_id'] = fit['run_id']
        invalid = inventory['inputs'][data['run_id']]
        invalid['loop'] = dict(run_id=fit['run_id'], reference=fit['reference'], output=None)
        (target/'products.json').write_text(json.dumps(inventory))
        with self.assertRaisesRegex(v1.Error, 'cycle'):
            v1.verify_saved_inputs(target, root)
        invalid['loop']['reference'] = 'recipes/other'
        (target/'products.json').write_text(json.dumps(inventory))
        with self.assertRaisesRegex(v1.Error, 'identity'):
            v1.verify_saved_inputs(target, root)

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

        extra = self.temporary / 'with-inputs'
        result = run('products', self.folder, '--save-to', extra, '--with-lineage')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(saved_products.verify(extra)['inputs'], {dataset['run_id']: None, fit['run_id']: None})
        with self.assertRaisesRegex(v1.Error, '--with-lineage'):
            v1.verify_saved_inputs(target, fit['run_id'])
        for item in (dataset, fit):
            with self.assertRaisesRegex(v1.Error, 'unavailable'):
                v1.verify_saved_inputs(extra, item['run_id'])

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
    def test_verify_selected_files_groups_aliases_and_checks_each_whole_run_once(self):
        root, first, index, second, model = self.models()
        pairs = [('recipes/train', index), (second, model), (first, '.checkpoints/state'), (first, index)]
        args = ['verify-products', root, *(arg for pair in pairs for arg in ('--file', *pair))]
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as walk:
            report = v1.verify_saved_files(root, pairs)
        self.assertEqual(walk.call_count, 2)
        inventory = json.loads(self.manifest.read_text())
        self.assertEqual(report['project_id'], inventory['project_id'])
        spec = v1.capabilities()['offline_evidence']['verify_saved_files']
        self.assertEqual(report['format'], spec['result_format'])
        self.assertEqual(set(report), set(spec['result_keys']))
        for i, paths in enumerate([[index, '.checkpoints/state'], [model]]):
            row = inventory['products'][i]
            hashes = {p: hashlib.sha256((root / row['run_id'] / p).read_bytes()).hexdigest() for p in paths}
            self.assertEqual(report['products'][i], dict(row, files=hashes))
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        result = run(*args, database=False)
        self.assertIn('selected runs only', result.stdout)
        self.assertIn(report['products'][1]['files'][model], result.stdout)
        self.assertEqual(run(*args, '--index', database=False).returncode, 2)
        self.assertFalse(root.with_suffix('.html').exists())

    def test_selected_verification_rejects_sibling_damage_and_skips_other_payloads(self):
        root, first, index, second, model = self.models()
        (self.output / 'one.safetensors').write_bytes(b'changed')
        self.assertEqual(len(v1.verify_saved_files(root, [(second, model)])['products']), 1)
        self.assertEqual(run('verify-products', root, database=False).returncode, 1)
        result = run('verify-products', root, '--file', second, model, '--file', first, index, '--json', database=False)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.stdout)
        (self.output / 'one.safetensors').unlink()
        (self.output / 'one.safetensors').symlink_to(self.source / 'one.safetensors')
        with self.assertRaises(v1.Error):
            v1.verify_saved_files(root, [(first, index)])

    def test_selected_verification_rejects_invalid_paths_and_ambiguous_or_missing_files(self):
        root, first, index, _, _ = self.models()
        for pairs in [None, [], ['ab'], [{}], [([], index)], [(first, None)], [(first, index)] * 257,
                      [('111111', index)], [('abcdef', index)], [(first, 'absent')], [(first, '.checkpoints')],
                      [(first, '../products.json')], [(first, '/file')], [(first, 'a\nb')], [(first, 'a' * 4097)]]:
            with self.subTest(pairs=str(pairs)[:100]), self.assertRaises(v1.Error):
                v1.verify_saved_files(root, pairs)

    def test_selected_verification_refuses_inventory_change_after_walk(self):
        root, first, index, _, _ = self.models()
        verify = integrity.verified_files

        def change(*args, **kwargs):
            result = verify(*args, **kwargs)
            inventory = json.loads(self.manifest.read_text())
            inventory['project_id'] = '3' * 32
            self.manifest.write_text(json.dumps(inventory))
            return result

        with patch.object(integrity, 'verified_files', change), self.assertRaisesRegex(v1.Error, 'metadata changed'):
            v1.verify_saved_files(root, [(first, index)])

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

    def models(self, separate=False):
        index = 'model.safetensors.index.json'
        name = 'body.weight'
        (self.source / index).write_text(json.dumps({'weight_map': {name: 'one.safetensors'}}))
        (self.source / 'one.safetensors').write_bytes(safetensors([(name, 'BF16', [2], b'\x80?\x00@')]))
        self.row['content_sha256'] = integrity.tree_digest(self.source)
        second = self.source.with_name('second')
        second.mkdir()
        (second / 'model.safetensors').write_bytes(safetensors([
            (name, 'F32', [2], packed('F32', [4, 6])),
            ('head.bias', 'F32', [1], packed('F32', [3]))]))
        other = dict(self.row, run_id='111111' + '2' * 26, reference='recipes/base', adopted=True,
                     scratch=False, directory=str(second), content_sha256=integrity.tree_digest(second))
        if separate:
            self.save()
            saved_products.save(self.target.with_name('baseline'), self.project, '3' * 32, self.project, [other])
        else:
            saved_products.save(self.target, self.project, '2' * 32, self.project, [self.row, other])
        return self.target, '1111111', index, '1111112', 'model.safetensors'

    def test_one_inventory_pin_for_weights_in_the_same_copy(self):
        from tuldok_project import inside_weights

        args = self.models()
        manifest = self.target/'products.json'
        pin = hashlib.sha256(manifest.read_bytes()).hexdigest()
        expected = v1.compare_saved_weights(*args, engine='exact')
        cmd = run('compare-saved-weights', *args, '--json', '--engine', 'exact',
                  '--expect-inventory', pin, database=False)
        self.assertEqual(json.loads(cmd.stdout), expected)
        with self.assertRaises(v1.Error):
            v1.compare_saved_weights(*args, expect_inventory=pin, expect_other_inventory=pin)
        with self.assertRaises(v1.Error):
            v1.compare_saved_weights(*args, other_directory=self.target, expect_inventory=pin,
                                     expect_other_inventory='0'*64)
        scan = inside_weights.scan_weights

        def rewrite(*a, **kw):
            result = scan(*a, **kw)
            with manifest.open('ab') as handle:
                handle.write(b' ')
            return result

        with patch.object(inside_weights, 'scan_weights', rewrite), self.assertRaisesRegex(v1.Error, 'digest'):
            v1.compare_saved_weights(*args, expect_inventory=pin)

    def during_weight_check(self, change, *, after=4):
        # Two selected trees before and after the scan. Let each real check finish.
        verify = saved_products._verify_run
        checked = 0

        def run(*args, **kwargs):
            nonlocal checked
            verify(*args, **kwargs)
            checked += 1
            if checked == after:
                change()

        return patch.object(saved_products, '_verify_run', run)

    def test_inventory_changed_during_last_weight_verification(self):
        args = self.models()
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()

        def rewrite():
            with self.manifest.open('ab') as handle:
                handle.write(b' ')

        with self.during_weight_check(rewrite), self.assertRaisesRegex(v1.Error, 'digest'):
            v1.compare_saved_weights(*args, expect_inventory=pin)

    def test_weight_origins_are_current_after_both_tree_checks(self):
        args = self.models()
        original = self.manifest.read_bytes()
        changed = json.loads(original)
        changed['project_id'] = 'a' * 32
        for after in (2, 4):
            self.manifest.write_bytes(original)
            with self.subTest(after=after), self.during_weight_check(
                    lambda: self.manifest.write_text(json.dumps(changed)), after=after):
                with self.assertRaisesRegex(v1.Error, 'metadata changed'):
                    v1.compare_saved_weights(*args, engine='exact')

    def test_pinned_weight_pair_rechecks_membership_of_both_exports(self):
        args = self.models(separate=True)
        other = self.target.with_name('baseline')
        left, right = [hashlib.sha256((root/'products.json').read_bytes()).hexdigest()
                       for root in (self.target, other)]
        options = dict(other_directory=other, expect_inventory=left, expect_other_inventory=right)
        for root in (self.target, other):
            unexpected = root / 'unexpected'
            with self.subTest(root=root), self.during_weight_check(unexpected.mkdir):
                try:
                    with self.assertRaisesRegex(v1.Error, 'directories do not match'):
                        v1.compare_saved_weights(*args, **options)
                finally:
                    if unexpected.is_dir():
                        unexpected.rmdir()
        self.assertIn('saved_products', v1.compare_saved_weights(*args, **options))

    def test_pinned_weights_refuse_changed_attribution_before_any_run_access(self):
        args = self.models(separate=True)
        other = self.target.with_name('baseline')
        a, b = [hashlib.sha256((p/'products.json').read_bytes()).hexdigest() for p in (self.target, other)]
        options = dict(other_directory=other, expect_inventory=a, expect_other_inventory=b)
        self.assertEqual(v1.compare_saved_weights(*args, **options),
                         v1.compare_saved_weights(*args, other_directory=other))
        flags = ('--other-directory', other, '--expect-inventory', a, '--expect-other-inventory', b)
        manifest = other/'products.json'
        data = json.loads(manifest.read_bytes())
        data['products'][0]['adopted'] = False
        data['products'][0]['commit'] = 'c'*40
        manifest.write_text(json.dumps(data))
        current = v1.compare_saved_weights(*args, other_directory=other)
        self.assertEqual(current['saved_products']['baseline']['commit'], 'c'*40)
        with patch.object(saved_products, '_read_ahead', side_effect=AssertionError):
            with self.assertRaisesRegex(v1.Error, 'digest'):
                v1.compare_saved_weights(*args, **options)
        cmd = run('compare-saved-weights', *args, '--json', *flags, database=False)
        self.assertEqual((cmd.returncode, cmd.stdout), (1, ''))
        self.assertIn('digest', cmd.stderr)

    def test_compare_moved_copies_offline_and_label_both_origins(self):
        _, *selection = self.models(separate=True)
        moved = self.target.rename(self.target.with_name('moved copy'))
        other = self.target.with_name('baseline')
        self.state.unlink()
        args = ['compare-saved-weights', moved, *selection, '--other-directory', other]
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 3, result.stderr)
        scan = json.loads(result.stdout)
        spec = v1.capabilities()['offline_evidence']['compare_saved_weights']
        self.assertEqual(scan['format'], spec['result_format'])
        self.assertEqual(set(scan), set(spec['result_keys']))
        exact = v1.compare_saved_weights(moved, *selection, other_directory=other, engine='exact')
        self.assertEqual(set(exact), set(spec['result_variants'][exact['format']]))
        self.assertFalse(scan['coverage']['selection_complete'])
        self.assertEqual(scan['total']['difference_norm'], 5)
        self.assertNotIn(str(moved.parent), result.stdout)
        for side, root in [('candidate', moved), ('baseline', other)]:
            inventory = saved_products.verify(root)
            expected = dict(inventory['products'][0], project_id=inventory['project_id'])
            self.assertEqual(scan['saved_products'][side], expected)
        scoped = run(*args, '--layer', 'body', '--json', database=False)
        self.assertEqual(scoped.returncode, 0, scoped.stderr)
        self.assertEqual(json.loads(scoped.stdout), v1.compare_saved_weights(
            moved, *selection, other_directory=other, select_layers=['body']))
        named = run('compare-saved-weights', moved, 'recipes/train', selection[1],
                    'recipes/base', selection[3], '--other-directory', other, '--layer', 'body', '--json',
                    database=False)
        self.assertEqual(named.returncode, 0, named.stderr)
        self.assertEqual(json.loads(named.stdout), json.loads(scoped.stdout))
        text = run(*args, '--layer', 'body', database=False)
        self.assertEqual(text.returncode, 0, text.stderr)
        for label in ('scratch', 'adopted', 'recipes/base', 'Selected layers only',
                      repr(selection[1]), repr(selection[3])):
            self.assertIn(label, text.stdout)
        self.assertFalse(v1.capabilities()['saved_weight_scan']['requires_database'])

    def test_saved_scan_checks_both_copies_of_the_same_run_concurrently(self):
        import shutil
        import threading

        self.state.write_bytes(b'x' * (2 * integrity.CHUNK))
        _, ref, index, *_ = self.models()
        left, right = (shutil.copytree(self.target, self.target.with_name(name)) for name in ('left', 'right'))
        barrier = threading.Barrier(2, timeout=5)
        digest = integrity._digest
        checked = []

        def overlap(path, *args, **kwargs):
            if Path(path).name == 'state':
                checked.append(Path(path))
                barrier.wait()
            return digest(path, *args, **kwargs)

        with patch.object(integrity, '_digest', overlap), patch.object(os, 'sched_getaffinity', return_value={0, 1}):
            result = v1.compare_saved_weights(left, ref, index, ref, index, other_directory=right, engine='exact')
        self.assertTrue(result['total']['identical'])
        states = [root / self.row['run_id'] / '.checkpoints' / 'state' for root in (left, right)]
        self.assertCountEqual(checked, states)
        states[1].write_bytes(b'changed')
        with self.assertRaisesRegex(v1.Error, 'differs from run'):
            v1.compare_saved_weights(left, ref, index, ref, index, other_directory=right)

    def test_saved_scan_rejects_a_link_before_reading_ahead_on_either_tree(self):
        args = self.models()
        second = self.target / ('111111' + '2' * 26)
        elsewhere = second.rename(self.source.with_name('elsewhere'))
        second.symlink_to(elsewhere)
        with patch.object(integrity.ReadAhead, '__call__', side_effect=AssertionError('unexpected read')):
            with self.assertRaisesRegex(v1.Error, 'without links'):
                v1.compare_saved_weights(*args)

    def test_saved_scan_checks_selection_and_complete_output_digest(self):
        args = self.models()
        for selector in ('111111', '11111', 'a' * 32, '../outside', ''):
            with self.subTest(selector=selector), self.assertRaises(v1.Error):
                v1.compare_saved_weights(self.target, selector, *args[2:])
        for address in ('../model.safetensors', 'model.pt', '/outside.safetensors'):
            with self.subTest(address=address), self.assertRaises(v1.Error):
                v1.compare_saved_weights(*args[:2], address, *args[3:])
        (self.output / '.checkpoints' / 'state').write_bytes(b'corrupt')
        rejected = run('compare-saved-weights', *args, '--json', database=False)
        self.assertEqual((rejected.returncode, rejected.stdout), (1, ''))
        self.assertIn('differs from run', rejected.stderr)
        # Comparing two files of the same selected product ignores unrelated output bytes.
        report = v1.compare_saved_weights(self.target, *args[3:], *args[3:])
        self.assertEqual(report['total']['difference_norm'], 0)
        with self.assertRaises(ValueError):
            saved_products.verify(self.target)

    def test_saved_scan_detects_a_change_during_analysis(self):
        args = self.models()
        from tuldok_project import inside_weights
        scan = inside_weights.scan_weights

        def change(*arguments, **options):
            result = scan(*arguments, **options)
            (self.output / 'one.safetensors').unlink()
            return result

        with patch.object(inside_weights, 'scan_weights', change), self.assertRaises(v1.Error):
            v1.compare_saved_weights(*args)

    def test_saved_reference_must_identify_one_subject(self):
        directory, _, path, other, other_path = self.models()
        inventory = json.loads(self.manifest.read_bytes())
        for side, row in zip(('a', 'b'), inventory['products'], strict=True):
            row.update(reference='benchmarks/score', subject=side)
        self.manifest.write_text(json.dumps(inventory))
        with self.assertRaisesRegex(v1.Error, 'Ambiguous'):
            v1.compare_saved_weights(directory, 'benchmarks/score', path, other, other_path)
        result = v1.compare_saved_weights(directory, '1111111', path, other, other_path)
        self.assertEqual(result['saved_products']['candidate']['subject'], 'a')

    def test_saved_scan_refuses_an_inventory_switch(self):
        args = self.models()
        from tuldok_project import inside_weights
        scan = inside_weights.scan_weights

        def change(*arguments, **options):
            result = scan(*arguments, **options)
            data = json.loads(self.manifest.read_bytes())
            data['project_id'] = 'a' * 32
            self.manifest.write_text(json.dumps(data))
            return result

        with patch.object(inside_weights, 'scan_weights', change), self.assertRaisesRegex(v1.Error, 'metadata changed'):
            v1.compare_saved_weights(*args)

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
