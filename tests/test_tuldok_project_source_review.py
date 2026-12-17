"""A source suggestion is optional authoring help. Only the reviewed paths travel."""
import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import store, v1


class Review(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.code = self.root / 'code'
        self.code.mkdir()
        self.command = ['python', '-Bm', 'sample.exercise.fit', '--label', 'ignored.json']
        self.write('sample/__init__.py', 'raise AssertionError("do not import")')
        self.write('sample/__main__.py', 'import wrong')
        self.write('sample/exercise/fit.py', 'from .. import model as learner\nfrom sample import model\n')
        self.write('sample/model.py', """
from pathlib import Path
from .exercise.fit import check
def load():
    import data.loader
    import numpy
""")
        self.write('data/loader.py', """
from pathlib import Path
CONFIG = Path(__file__).with_name('rules.json')
""")
        self.write('data/rules.json', '{}')
        self.write('ignored.json', '{}')
        self.expected = ['sample/__init__.py', 'sample/exercise/fit.py', 'sample/model.py',
                         'data/loader.py', 'data/rules.json']

    def write(self, path, content):
        file = self.code / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)

    def test_once_without_a_database_or_execution(self):
        with patch('ast.parse', wraps=ast.parse) as parse:
            result = v1.sources(self.code, self.command)
            self.assertEqual(parse.call_count, 4)
        self.assertEqual(result['sources'], self.expected)
        self.assertTrue(result['notes'])
        cli = run('sources', self.code, '--', *self.command, database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), result)
        self.assertNotIn(str(self.root), cli.stdout)
        self.assertFalse((self.code / 'project').exists())

    def test_script_search_starts_beside_script(self):
        self.write('tools/start.py', 'import model')
        self.write('tools/model.py', '')
        self.write('model.py', '')
        self.assertEqual(v1.sources(self.code, ['python', './tools/start.py'])['sources'],
                         ['tools/start.py', 'tools/model.py'])
        self.assertEqual(v1.sources(self.code, ['python', '-P', 'tools/start.py'])['sources'],
                         ['tools/start.py'])
        self.assertEqual(v1.sources(self.code, ['python', '-m', 'sample'])['sources'],
                         ['sample/__init__.py', 'sample/__main__.py'])

    def test_uncertainty_and_boundaries(self):
        self.write('tools.py', 'import broken, linked, large, missing.local\n__import__(name)\n'
                   'cfg = Path(__file__).with_name("absent.json")')
        self.write('broken.py', 'private text')
        self.write('large.py', '#' * (1024 * 1024 + 1))
        (self.root / 'outside').write_text('import secret')
        (self.code / 'linked.py').symlink_to(self.root / 'outside')
        self.write('secret.py', '')
        result = v1.sources(self.code, ['python', 'tools.py'])
        self.assertEqual(result['sources'], ['tools.py', 'broken.py', 'large.py'])
        for term in ('broken.py', 'linked.py', 'large.py', 'dynamic imports in tools.py', 'absent.json'):
            self.assertIn(term, ' '.join(result['notes']))
        self.assertNotIn('private text', str(result))
        for args in (['python', 'linked.py'], ['python', '../outside'], ['python', '-c', 'pass'],
                     ['python', '-m', 'unknown'], ['python', 'bad.py'], ['other', 'tools.py']):
            with self.subTest(args=args), self.assertRaises(v1.Error):
                v1.sources(self.code, args)

    def test_skip_linked_directory_and_reject_outside_config(self):
        (self.code / 'other').symlink_to(self.root, target_is_directory=True)
        (self.root / 'secret.py').write_text('import ignored')
        self.write('start.py', 'import other.secret\np = Path(__file__).with_name("../private.json")')
        review = v1.sources(self.code, ['python', 'start.py'])
        self.assertEqual(review['sources'], ['start.py'])
        self.assertIn('configuration path', str(review['notes']))
        self.assertIn('other', str(review['notes']))
        self.assertNotIn('private.json', str(review))
        with self.assertRaises(v1.Error):
            v1.sources(self.code, ['python', '-m', 'other.secret'])

    def test_incomplete_graph_never_becomes_an_oversized_review(self):
        self.write('start.py', '\n'.join(f'import m{i}' for i in range(256)))
        for i in range(256):
            self.write(f'm{i}.py', '')
        with self.assertRaisesRegex(v1.Error, 'Too many'):
            v1.sources(self.code, ['python', 'start.py'])

    @unittest.skipUnless(DATABASE, 'Use a disposable project database.')
    def test_reuse_reviewed_list_and_manual_additions(self):
        review = v1.sources(self.code, self.command)
        reviewed = self.root / 'review.json'
        project = self.code / 'study'
        options = ['--sources-from', reviewed, '--source', 'ignored.json', '--output', 'cases=cases.csv']
        reviewed.write_text('{"sources":"data"}')
        bad = run('script', *options, '--package', 'numpy=2.3.5', project, 'bad', '--', *self.command)
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(project.exists())
        reviewed.write_text(json.dumps(review))
        self.write('sample/model.py', 'import changed')
        self.write('changed.py', '')
        cli = run('script', *options, '--package', 'numpy=2.3.5', project, 'control', '--', *self.command)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.addCleanup(store.drop_project, json.loads((project / 'tuldok.json').read_text())['id'])
        expected = self.expected + ['ignored.json']
        self.assertEqual(json.loads(cli.stdout)['definition']['run']['sources'], expected)
        args = dict(name='variant', command=self.command, outputs={'cases': 'cases.csv'}, sources=expected)
        with patch('tuldok_project.v1.sources', side_effect=AssertionError), v1.Project(project, edit=True) as session:
            draft = session.call('draft_script', **args)
            session.call('revert_definition', reference=draft['target'])
            saved = v1.script(project, **args)
            self.assertEqual(draft['definition'], saved['definition'])
            self.assertEqual(saved['definition']['run']['sources'], expected)
