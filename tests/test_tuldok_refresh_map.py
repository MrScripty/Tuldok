"""Refreshing a saved collection reads committed recipe graphs without opening any project."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import FIXTURE, run
from tuldok_project import folder, research_collection as maps, snapshot


def commit(repo, message='study'):
    subprocess.run(['git', 'init', '-q', repo], check=True)
    subprocess.run(['git', '-C', repo, 'add', '.'], check=True)
    subprocess.run(['git', '-C', repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '-qm', message], check=True)


class Refresh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'research.map.json'
        self.repo = self.root / 'first'
        shutil.copytree(FIXTURE / 'project', self.repo / 'project')
        self.recipe = self.repo / 'project/recipes/stepper-k2.json'
        commit(self.repo)

    def update(self):
        return maps.refresh(self.path, [self.root])

    def test_cli_check_then_publish_once_without_database(self):
        args = 'refresh-map', self.path, self.root, self.repo, '--json'
        check = run(*args, '--check', database=False)
        self.assertEqual(check.returncode, 3, check.stderr)
        self.assertEqual(json.loads(check.stdout)['projects'], 1)
        self.assertFalse(self.path.exists())
        result = run(*args, database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = self.path.read_bytes()
        self.assertNotIn(b'learning_rate', saved)
        self.assertNotIn(bytes(self.root), saved)
        row = json.loads(saved)['studies'][0]['models'][-1]
        self.assertEqual(row['links'], {'recipes/stepper-k1': ['Design', 'Input · start']})
        self.assertEqual(row['comparedWith'], ['recipes/stepper-k1'])
        self.assertEqual(row['seed'], 2)
        self.recipe.write_text('dirty')
        result = run(*args, '--check', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['added'], [])
        self.assertEqual(self.path.read_bytes(), saved)

    def test_one_commit_even_when_a_branch_arrives_during_the_read(self):
        required = snapshot.ProjectDocuments.required

        def change(tree, *args):
            child = json.loads(self.recipe.read_text())
            child.update(title='Branch', derived_from='recipes/stepper-k2')
            self.recipe.with_name('stepper-k3.json').write_text(json.dumps(child))
            commit(self.repo, 'add branch')
            return required(tree, *args)

        with patch.object(snapshot.ProjectDocuments, 'required', change):
            self.update()
        first = json.loads(self.path.read_bytes())['studies'][0]
        self.assertEqual(len(first['models']), 3)
        self.assertEqual(self.update()['studies'], 2)
        old, new = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(old, first)
        self.assertNotEqual(old['revision'], new['revision'])
        self.assertIn('recipes/stepper-k2', new['models'][-1]['links'])
        (self.repo / 'note').write_text('new note')
        commit(self.repo)
        with patch.object(maps, '_publish', side_effect=AssertionError):
            self.assertEqual(self.update()['added'], [])

    def test_keep_distinct_project_ids_and_opaque_prior_fields(self):
        self.update()
        self.path.write_bytes(self.path.read_bytes().replace(b'"seed": 2', b'"seed": 2, "score": 2.0000'))
        other = self.root / 'second'
        shutil.copytree(self.repo / 'project', other / 'project')
        manifest = other / 'project/tuldok.json'
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), id='a' * 32)))
        commit(other)
        self.assertEqual(self.update()['studies'], 2)
        self.assertIn(b'2.0000', self.path.read_bytes())
        self.assertEqual(self.update()['added'], [])

    def test_refuse_missing_comparison_cycle_and_link(self):
        self.update()
        saved = self.path.read_bytes()
        recipe = json.loads(self.recipe.read_text())
        recipe['compared_with'][0]['recipe'] = 'recipes/absent'
        self.recipe.write_text(json.dumps(recipe))
        commit(self.repo)
        with self.assertRaisesRegex(ValueError, 'comparisons'):
            self.update()
        recipe.pop('compared_with')
        recipe['derived_from'] = 'recipes/stepper-k2'
        self.recipe.write_text(json.dumps(recipe))
        commit(self.repo)
        with self.assertRaises(ValueError):
            self.update()
        self.recipe.unlink()
        self.recipe.symlink_to('stepper-k1.json')
        commit(self.repo)
        with self.assertRaisesRegex(ValueError, 'regular'):
            self.update()
        self.assertEqual(self.path.read_bytes(), saved)

    def test_damaged_or_linked_destination(self):
        self.path.write_text('{')
        result = run('refresh-map', self.path, self.repo, database=False)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(self.path.read_text(), '{')
        self.path.unlink()
        self.update()
        data = json.loads(self.path.read_bytes())
        data['studies'][0]['models'][0]['origin'] = {'study': 'gone'}
        self.path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'import'):
            self.update()
        self.path.unlink()
        self.path.symlink_to(self.recipe)
        with self.assertRaises(folder.Unsafe):
            self.update()

    def test_failure_and_concurrent_change_leave_no_partial_output(self):
        with maps._locked(self.root), self.assertRaisesRegex(ValueError, 'Another refresh'):
            self.update()
        with patch.object(maps, 'MAP_LIMIT', 100), self.assertRaisesRegex(ValueError, '8 MiB'):
            self.update()
        with patch.object(maps.os, 'replace', side_effect=OSError), self.assertRaises(OSError):
            self.update()
        self.assertEqual(list(self.root.iterdir()), [self.repo])
        publish = maps._publish

        def intervene(*args):
            self.path.write_bytes(b'other edits')
            publish(*args)

        with patch.object(maps, '_publish', intervene), self.assertRaisesRegex(ValueError, 'changed'):
            self.update()
        self.assertEqual(self.path.read_bytes(), b'other edits')

    def analysis(self):
        source = json.loads((self.repo/'project/tuldok.json').read_bytes())
        revision = subprocess.check_output(['git', '-C', self.repo, 'rev-parse', 'HEAD'], text=True).strip()
        other = self.root/'analysis'
        project = other/'project'
        shutil.copytree(FIXTURE/'project/steps', project/'steps')
        (project/'tuldok.json').write_text(json.dumps(dict(source, id='e'*32)))
        step = project/'steps/solver.json'
        body = json.loads(step.read_bytes())
        body['run']['sources'].append('evidence')
        step.write_text(json.dumps(body))
        file = other/'code/evidence/first-products.json'
        file.parent.mkdir(parents=True)
        item = dict(reference='recipes/early-fit', subject='', run_id='b'*32, content_sha256='d'*64,
                    commit=revision, scratch=False, adopted=False)
        inventory = dict(format='tuldok_saved_products_v1', project_id=source['id'], products=[item])
        file.write_text(json.dumps(inventory))
        (other/'code/products.json').write_text('outside the declared sources')
        commit(other)
        return other, file

    def test_recorded_inputs_link_to_source_and_reject_broken_history(self):
        other, file = self.analysis()
        item = json.loads(file.read_bytes())
        run = item['products'][0]['run_id']
        item.update(format='tuldok_saved_products_v2', inputs={run: {}})
        file.write_text(json.dumps(item))
        commit(other)
        maps.refresh(self.path, [self.repo, other])
        source, analysis = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(analysis['links'], {source['id']: ['Inventory revision']})
        self.assertEqual(analysis['inventorySources'][0]['sha256'], hashlib.sha256(file.read_bytes()).hexdigest())
        self.assertNotIn(run, self.path.read_text())
        # The recorded run history is part of the source, even with identical product rows.
        edge = dict(run_id='f'*32, reference='recipes/base', output='weights')
        item['inputs'][run]['base'] = edge
        file.write_text(json.dumps(item))
        commit(other)
        self.assertEqual(self.update()['studies'], 3)
        previous = self.path.read_bytes()
        edge.update(run_id=run, reference=item['products'][0]['reference'])
        file.write_text(json.dumps(item))
        commit(other)
        with self.assertRaisesRegex(ValueError, 'cycle'):
            self.update()
        self.assertEqual(self.path.read_bytes(), previous)

    def test_restore_missed_inventory_in_place_even_when_the_source_is_offline(self):
        other, file = self.analysis()
        second = file.with_name('second-products.json')
        item = json.loads(file.read_bytes())
        item.update(format='tuldok_saved_products_v2', inputs={item['products'][0]['run_id']: {}})
        second.write_text(json.dumps(item))
        commit(other)
        # Reconstruct the previous scanner's metadata for this exact commit.
        maps.refresh(self.path, [other])
        data = json.loads(self.path.read_bytes())
        study, = data['studies']
        hashes = [(step.name, hashlib.sha256(step.read_bytes()).hexdigest())
                  for step in sorted((other/'project/steps').glob('*.json'))]
        prior = study['inventorySources'][:1]
        digest = hashlib.sha256(json.dumps([hashes, prior]).encode()).hexdigest()
        study.update(analysisDigest=digest, inventorySources=prior, title='Curated', report='paper.html')
        self.path.write_text(json.dumps(data))
        previous = self.path.read_bytes()
        preview = maps.refresh(self.path, [other], check=True)
        self.assertEqual((preview['added'], preview['linked']), ([], ['Curated']))
        self.assertEqual(self.path.read_bytes(), previous)
        maps.refresh(self.path, [other])
        updated, = json.loads(self.path.read_bytes())['studies']
        for field in ('title', 'id', 'report'):
            self.assertEqual(study[field], updated[field])
        self.assertEqual(len(updated['inventorySources']), 2)
        self.assertNotEqual(updated['analysisDigest'], digest)
        self.assertEqual(self.update()['linked'], ['Curated'])
        stable = self.path.read_bytes()
        self.assertFalse(self.update()['linked'])
        self.assertEqual(self.path.read_bytes(), stable)

    def test_repaired_id_stays_stable_if_a_later_commit_drops_the_new_inventory(self):
        other, file = self.analysis()
        item = json.loads(file.read_bytes())
        file.unlink()
        commit(other)
        maps.refresh(self.path, [other])
        old = json.loads(self.path.read_bytes())
        item.update(format='tuldok_saved_products_v2', inputs={item['products'][0]['run_id']: {}})
        file.write_text(json.dumps(item))
        commit(other)
        # Older readers ignored the new format and keyed the entry as if the file were absent.
        prior, = old['studies']
        prior['revision'] = subprocess.check_output(['git', '-C', other, 'rev-parse', 'HEAD'], text=True).strip()
        self.path.write_text(json.dumps(old))
        self.assertEqual(maps.refresh(self.path, [other])['linked'], [prior['title']])
        file.unlink()
        commit(other)
        maps.refresh(self.path, [other])
        restored, independent = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(restored['id'], prior['id'])
        self.assertNotEqual(independent['id'], prior['id'])
        self.assertTrue(restored['inventorySources'])
        self.assertEqual(independent['inventorySources'], [])
        self.assertFalse(maps.refresh(self.path, [other])['added'])

    def test_analysis_before_source_and_exact_revision_after_new_fit(self):
        other, file = self.analysis()
        maps.refresh(self.path, [other])
        first = json.loads(self.path.read_bytes())['studies'][0]
        self.assertEqual(first['links'], {})
        self.assertEqual(first['models'], [])
        self.assertEqual(len(first['inventorySources']), 1)
        self.assertNotIn('b'*32, self.path.read_text())
        file.write_text('dirty')
        self.assertFalse(maps.refresh(self.path, [other])['added'])
        self.assertEqual(self.update()['linked'], [first['title']])
        analysis, original = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(analysis['links'], {original['id']: ['Inventory revision']})
        self.recipe.write_text(self.recipe.read_text()+'\n')
        commit(self.repo)
        self.assertEqual(self.update()['studies'], 3)
        self.assertEqual(json.loads(self.path.read_bytes())['studies'][0], analysis)
        self.assertFalse(self.update()['linked'])

    def test_analysis_project_match_becomes_ambiguous_and_inventory_change_is_new(self):
        other, file = self.analysis()
        item = json.loads(file.read_bytes())
        item['products'][0]['scratch'] = True
        file.write_text(json.dumps(item))
        commit(other)
        maps.refresh(self.path, [self.repo, other])
        source, study = json.loads(self.path.read_bytes())['studies']
        self.assertEqual(study['links'], {source['id']: ['Inventory project only']})
        self.recipe.write_text(self.recipe.read_text()+'\n')
        commit(self.repo)
        self.assertEqual(self.update()['linked'], [study['title']])
        self.assertFalse(json.loads(self.path.read_bytes())['studies'][1]['links'])
        item['products'][0]['scratch'] = False
        file.write_text(json.dumps(item))
        commit(other)
        self.assertEqual(self.update()['studies'], 4)
        self.assertEqual(json.loads(self.path.read_bytes())['studies'][-1]['links'],
                         {source['id']: ['Inventory revision']})
        saved = self.path.read_bytes()
        item['products'][0]['run_id'] = 'broken'
        file.write_text(json.dumps(item))
        commit(other)
        with self.assertRaisesRegex(ValueError, 'run metadata'):
            self.update()
        self.assertEqual(self.path.read_bytes(), saved)
