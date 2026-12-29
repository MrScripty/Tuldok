"""Cross-project ancestry stays explicit, local and distinct from study order."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from scripts.research_map import collect, render
from tuldok_project import integrity, saved_products


class LibraryMap(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root/'sample'
        source = Path(__file__).parent/'fixtures/tuldok_project/minimal/project'
        shutil.copytree(source, self.project)
        (self.root/'Read me #2.md').touch()
        self.study = dict(id='first', title='First', report='Read me #2.md', project='sample', revision='v1')

    def test_design_and_input_both_survive_across_revisions(self):
        second = dict(self.study, id='second', follows='first', revision='v2')
        first, later = collect(self.root, [self.study, second])
        self.assertEqual(first['models'], later['models'])
        self.assertEqual(later['links'], {'first': ['Follow-up']})
        self.assertEqual(first['report'], 'Read%20me%20%232.md')
        models = {m['id']: m for m in first['models']}
        child = models['recipes/stepper-k2']
        self.assertEqual(child['links'], {'recipes/stepper-k1': ['Design', 'Input · start']})
        self.assertEqual(models['recipes/stepper-k1']['links'], {'recipes/early-fit': ['Design']})
        self.assertEqual(models['recipes/early-fit']['links'], {})
        self.assertEqual(child['sha256'], hashlib.sha256((self.root/child['source']).read_bytes()).hexdigest())

    def test_only_selected_settings_are_embedded(self):
        self.study['fields'] = {'epochs': 'Epochs'}
        rows = collect(self.root, [self.study])
        child = next(m for m in rows[0]['models'] if m['id'] == 'recipes/stepper-k2')
        self.assertEqual(child['fields'], {'Epochs': 2})
        self.assertEqual(child['seed'], 2)
        self.assertNotIn('learning_rate', render(rows))

    def test_incomplete_recipe_or_cycle_is_not_a_root(self):
        for extra in (dict(follows='unknown'), dict(follows='first')):
            with self.assertRaises(ValueError):
                collect(self.root, [self.study | extra])
        with self.assertRaises(ValueError):
            collect(self.root, [self.study, self.study])
        (self.project/'recipes/stepper-k1.json').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing map parent'):
            collect(self.root, [self.study])

    def test_only_explicit_checkpoints_with_matching_bytes(self):
        path = self.root/'model'
        path.write_bytes(b'original')
        state = dict(id='root', title='Starting state', path='model', sha256=hashlib.sha256(b'original').hexdigest())
        entry = dict(id='fork', title='Branches', report=self.study['report'],
                     checkpoints=[state, dict(state, id='continued', parent='root')])
        row = collect(self.root, [entry])[0]
        self.assertEqual(row['models'][1]['links'], {'root': ['Checkpoint']})
        path.write_bytes(b'modified')
        with self.assertRaisesRegex(ValueError, 'Changed checkpoint'):
            collect(self.root, [entry])

    def test_import_checks_both_saved_trees_and_ignores_private_receipt_paths(self):
        source, target = 'recipes/early-fit', 'recipes/stepper-k1'
        project = json.loads((self.project/'tuldok.json').read_bytes())['id']

        def product(name, ref, run, filename, adopted):
            folder = self.root/name/run
            folder.mkdir(parents=True)
            (folder/filename).write_bytes(b'weights')
            row = dict(reference=ref, run_id=run, content_sha256=integrity.tree_digest(folder),
                       adopted=adopted, scratch=False, commit='' if adopted else 'c'*40, subject='')
            data = dict(format=saved_products.FORMAT, project_id=project, products=[row])
            (folder.parent/'products.json').write_text(json.dumps(data))
            return dict(row, project_id=project)

        original = product('src', source, 'a'*32, 'model', False)
        dest = product('dst', target, 'b'*32, 'copy', True)
        digest = hashlib.sha256(b'weights').hexdigest()
        file = dict(saved_path='model', path='copy', saved_sha256=digest, source='private/path')
        row = dict(action='adopt', saved_product=original, reference=target, run_id=dest['run_id'], files=[file])
        receipt = self.root/'receipt.json'
        receipt.write_text(json.dumps(dict(entries=[row])))
        evidence = dict(study='first', receipt='receipt.json', source_products='src', products='dst')
        second = dict(self.study, id='second', imports=[evidence])
        studies = collect(self.root, [second, self.study])
        model = next(m for m in studies[0]['models'] if m['id'] == target)
        self.assertEqual(model['origin']['study'], 'first')
        self.assertEqual(model['origin']['run_id'], original['run_id'])
        self.assertEqual(model['origin']['import_run_id'], dest['run_id'])
        self.assertNotIn('private/path', render(studies))
        for changed in [dict(row, saved_product=dict(original, commit='d'*40)), dict(row, run_id='b'*6),
                        dict(row, files=[file, file]), dict(row, reference=source)]:
            receipt.write_text(json.dumps(dict(entries=[changed])))
            with self.assertRaises(ValueError):
                collect(self.root, [second, self.study])
        for key, value in [('saved_sha256', '0'*64), ('path', 'missing')]:
            changed = dict(row, files=[dict(file, **{key: value})])
            receipt.write_text(json.dumps(dict(entries=[changed])))
            with self.assertRaises(ValueError):
                collect(self.root, [second, self.study])
        receipt.write_text(json.dumps(dict(entries=[row])))
        for path in (self.root/'src'/original['run_id']/'model', self.root/'dst'/dest['run_id']/'copy'):
            path.write_bytes(b'changed')
            with self.assertRaises((ValueError, OSError)):
                collect(self.root, [second, self.study])
            path.write_bytes(b'weights')

    def test_local_reports_and_inert_payload(self):
        for name in ('missing.md', str(Path(__file__).resolve()), 'sample/recipes'):
            with self.assertRaises(ValueError):
                collect(self.root, [dict(self.study, report=name)])
        study = dict(id='read', title='</script><script>alert(1)</script>', report=self.study['report'])
        rows = collect(self.root, [study])
        self.assertEqual(rows[0]['models'], [])
        page = render(rows)
        self.assertNotIn(study['title'], page)
        self.assertEqual(json.loads(page.split('type="application/json">')[1].split('</script>')[0]), rows)
