"""Check the offline audit against local archives without changing the working checkout."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.research_map import collect, render

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'docs/plans/single-computer-ai-research/a38_coverage.py'


class Coverage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.library = root / 'collection'
        self.library.mkdir()
        self.repo = root / 'project'
        self.repo.mkdir()
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.name', 'Study fixture')
        self.git('config', 'user.email', 'study@example.invalid')
        self.git('config', 'commit.gpgsign', 'false')
        source = ROOT / 'tests/fixtures/tuldok_project/minimal/project'
        (self.repo / 'tuldok.json').write_bytes((source / 'tuldok.json').read_bytes())
        (self.repo / 'recipes').mkdir()
        for recipe in (source / 'recipes').glob('*.json'):
            (self.repo / 'recipes' / recipe.name).write_bytes(recipe.read_bytes())
        self.git('add', '.')
        self.git('commit', '-qm', 'original')
        (root / 'notes.md').touch()
        self.item = dict(id='original', title='Original', report='notes.md', project='project', revision='v1')
        self.saved = collect(root, [self.item])
        self.page = root / 'map.html'
        self.page.write_text(render(self.saved))
        self.bundle = self.library / 'study.bundle'

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.repo, check=True)

    def audit(self, *args):
        return subprocess.run([sys.executable, AUDIT, self.page, self.library, *args],
                              capture_output=True, text=True)

    def test_non_default_branch_needs_its_own_design_links(self):
        self.git('switch', '-qc', 'other')
        path = self.repo / 'recipes/stepper-k2.json'
        recipe = json.loads(path.read_bytes())
        del recipe['derived_from']
        path.write_text(json.dumps(recipe))
        self.git('commit', '-qam', 'retain input but remove design')
        other = collect(self.repo.parent, [dict(self.item, id='other')])
        self.git('branch', 'alias')
        self.git('switch', '-q', 'main')
        self.git('bundle', 'create', self.bundle, '--all')
        result = self.audit()
        self.assertIn('observed 2 excluded 0 missing 1', result.stdout)
        self.assertEqual(result.returncode, 1)
        page = render(self.saved + other)
        child = next(m for m in other[0]['models'] if m['id'] == 'recipes/stepper-k2')
        child['links']['recipes/stepper-k1'] = ['Design']
        self.page.write_text(render(self.saved + other))
        wrong_link = self.audit()
        self.assertEqual(wrong_link.returncode, 1, wrong_link.stderr)
        self.assertIn('missing 1', wrong_link.stdout)
        self.page.write_text(page)
        complete = self.audit()
        self.assertEqual(complete.returncode, 0, complete.stderr)
        self.assertIn('observed 2 excluded 0 missing 0', complete.stdout)

    def test_detached_head_and_named_branch_are_both_visible(self):
        self.git('switch', '--detach', '-q')
        path = self.repo / 'recipes/stepper-k2.json'
        path.write_bytes(path.read_bytes() + b'\n')
        self.git('commit', '-qam', 'detached definition')
        self.git('bundle', 'create', self.bundle, 'HEAD', '--branches')
        result = self.audit()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('observed 2 excluded 0 missing 1', result.stdout)

    def test_incremental_bundle_needs_the_explicit_reference(self):
        self.git('commit', '--allow-empty', '-qm', 'same model')
        self.git('bundle', 'create', self.bundle, 'HEAD^..HEAD')
        self.assertNotEqual(self.audit().returncode, 0)
        result = self.audit('--reference', self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('observed 1 excluded 0 missing 0', result.stdout)
