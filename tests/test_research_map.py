"""Cross-project ancestry stays explicit, local and distinct from study order."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from scripts.research_map import collect, render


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
