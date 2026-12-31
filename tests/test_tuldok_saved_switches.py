"""Matched intervention designs with one fixed training stream."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_tuldok_project_cli import run
from tuldok_project import integrity, saved_products, v1


class Switches(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project, self.outputs = self.root/'project', self.root/'outputs'
        self.outputs.mkdir()
        shutil.copytree(Path(__file__).parent/'fixtures/tuldok_project/buildable/project', self.project)
        self.git('init', '-q')
        self.options = dict(arms=('arm', 'x', 'y'), factors=('a', 'b'), anchor=0,
                            average_over=('future', 'turn', 'stay'), majority='increase')
        self.cells = {(0, 0): -3, (1, 0): 2, (0, 1): 1, (1, 1): 3,
                      (2, 0): -1, (0, 2): 1, (2, 2): 1}

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.root, '-c', 'user.name=Fixture',
                                        '-c', 'user.email=test@example.invalid', *args], text=True).strip()

    def build(self, *, confound=False, grouped=True, shifts=None, better="lower"):
        template = json.loads((self.project/'recipes/fit-b.json').read_bytes())
        path = self.project/'benchmarks/score.json'
        doc = json.loads(path.read_bytes())
        doc['metrics'][0]['better'] = better
        doc['subjects'] = []
        doc['cases']['count'] = 2
        if grouped:
            doc['summary'] = dict(group_by=['future'])
        rows = []
        for (a, b), gap in self.cells.items():
            for arm in ('y', 'x'):
                name = f'item-{len(rows)}'
                recipe = f'recipes/{name}'
                doc['subjects'].append(dict(name=name, recipe=recipe, argument='{recipe}/weights.json'))
                settings = dict(a=a, b=b, arm=arm, seed=11 + int(confound and arm == 'x'))
                template['run']['settings'] = settings
                (self.project/(recipe+'.json')).write_text(json.dumps(template))
                key = f'{len(rows):032x}'
                folder = self.outputs/key
                folder.mkdir()
                scores = []
                for case in (1, 2):
                    for future in (('turn', 'stay') if grouped else (None,)):
                        delta = gap + (1 if case == 1 else -1)
                        row = dict(case=str(case), metric='error', value=100*case + (delta if arm == 'y' else 0))
                        if shifts:
                            row['value'] += shifts.get((a, b), 0)
                        if grouped:
                            row.update(group=dict(future=future))
                            row['value'] += 1 if future == 'turn' else -1
                        scores.append(row)
                (folder/'values.json').write_text(json.dumps(dict(
                    format='tuldok_results_v1', benchmark='score', subject=name, commit='', produced='2026-12-30',
                    values=scores if arm == 'x' else scores[::-1])))
                rows.append(dict(reference='benchmarks/score', subject=name, run_id=key, scratch=False,
                                 adopted=False, content_sha256=integrity.tree_digest(folder)))
        path.write_text(json.dumps(doc))
        self.git('add', 'project')
        self.git('commit', '-qm', 'Design')
        commit = self.git('rev-parse', 'HEAD')
        for row in rows:
            row['commit'] = commit
        project_id = json.loads((self.project/'tuldok.json').read_bytes())['id']
        (self.outputs/'products.json').write_text(json.dumps(dict(
            format=saved_products.FORMAT, project_id=project_id, products=rows[::-1])))

    def read(self, **kwargs):
        return v1.compare_saved_switches(self.project, self.outputs, 'score', 'error', **(self.options | kwargs))

    def test_conditional_effects_and_omissions(self):
        self.build()
        (self.project/'recipes/item-0.json').unlink()
        report = self.read()
        spec = v1.capabilities()['offline_evidence']['compare_saved_switches']
        self.assertEqual(report['format'], spec['result_format'])
        self.assertEqual(set(report), set(spec['result_keys']))
        self.assertEqual(report['cells'][0]['gap'], -3)
        self.assertEqual(report['cells'][0]['baseline_mean'], 150)
        self.assertEqual(report['mean'], dict(first=3.5, second=4, both=5, interaction=-2.5))
        self.assertEqual(report['omissions'][0], dict(omitted=1, first=2, second=4, both=4, interaction=-2))
        # The first factor loses its strict majority when alternative 1 is left out.
        self.assertEqual(report['majority']['first'], dict(passed=False, overall_majority=True,
                                                          wrong_direction=[], failed_omissions=[1]))
        self.assertTrue(report['majority']['second']['passed'])
        self.assertFalse(report['fit_lineage_verified'])
        reverse = self.read(arms=('arm', 'y', 'x'), majority='decrease')
        self.assertEqual(reverse['mean']['interaction'], 2.5)
        self.assertTrue(reverse['majority']['second']['passed'])
        args = ('compare-saved-switches', self.project, self.outputs, 'score', 'error',
                '--arms', 'arm', 'x', 'y', '--factors', 'a', 'b', '--anchor', '0',
                '--average-over', 'future', 'turn', 'stay', '--majority', 'increase')
        script = ("import runpy, sys; sys.modules['psycopg'] = None; "
                  "runpy.run_module('tuldok_project', run_name='__main__')")
        result = subprocess.run([sys.executable, '-c', script, *args, '--json'],
                                cwd=Path(__file__).resolve().parents[1], timeout=60, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        text = run(*args, database=False).stdout
        self.assertIn('interaction', text)
        self.assertIn('omitting any one of [1]', text)
        self.assertEqual(run(*args, '--average-over', 'f', 'a', 'b', database=False).returncode, 2)

    def scores(self, *arms):
        return run('compare-saved-switches', self.project, self.outputs, 'score', 'error',
                   '--arms', 'arm', *arms, '--factors', 'a', 'b', '--anchor', '0',
                   '--average-over', 'future', 'stay', 'turn', database=False).stdout

    def test_apparent_gain_can_hide_two_worse_scores(self):
        self.cells.update({(1, 0): -7, (1, 2): 11, (2, 1): 12})
        self.build(shifts={(1, 0): 20, (0, 1): -1, (1, 1): -30})
        text = self.scores('x', 'y')
        self.assertIn('Arm means · a · b · x · y', text)
        self.assertIn('Anchor · 0 · 0 · 150 · 147', text)
        self.assertIn('Switch · 1 · 0 · 170 · 163 · both worse', text)
        self.assertIn('Switch · 1 · 1 · 120 · 123 · both better', text)
        self.assertEqual(text.count('both worse'), 1)
        self.assertEqual(text.count('both better'), 1)
        self.assertNotIn('Switch · 1 · 2', text)
        self.assertIn('Switch · 1 · 0 · 163 · 170 · both worse', self.scores('y', 'x'))

    def test_higher_is_better_and_a_tied_arm_cannot_count_as_a_gain(self):
        self.build(shifts={(1, 0): 20, (1, 1): -30}, better='higher')
        text = self.scores('x', 'y')
        self.assertIn('Switch · 1 · 0 · 170 · 172 · both better', text)
        self.assertIn('Switch · 1 · 1 · 120 · 123 · both worse', text)
        self.assertEqual(text.count('both better'), 1)

    def test_single_alternative_cannot_test_stability(self):
        self.cells = {k: v for k, v in self.cells.items() if 2 not in k}
        self.build(grouped=False)
        result = self.read(average_over=None)
        self.assertEqual(result['omissions'], [])
        self.assertIsNone(result['majority']['first']['passed'])

    def test_incomplete_switch(self):
        del self.cells[2, 0]
        self.build()
        with self.assertRaisesRegex(v1.Error, 'Missing'):
            self.read()

    def test_full_grid_keeps_unused_cells_and_checks_them(self):
        self.cells.update({(1, 2): 100, (2, 1): -100})
        self.build()
        report = self.read(majority=None)
        self.assertIsNone(report['majority'])
        self.assertEqual(len(report['cells']), 9)
        self.assertEqual(report['mean']['both'], 5)
        unused = report['cells'][5]
        self.assertEqual(unused['gap'], 100)
        (self.outputs/unused['candidate']['run_id']/'values.json').unlink()
        with self.assertRaises(v1.Error):
            self.read()

    def test_partial_extra_grid(self):
        self.cells[1, 2] = 100
        self.build()
        with self.assertRaisesRegex(v1.Error, 'full grid'):
            self.read()

    def test_uncontrolled_arm_difference(self):
        self.build(confound=True)
        with self.assertRaisesRegex(v1.Error, 'varies'):
            self.read()

    def test_refuse_ambiguous_labels_missing_levels_and_corruption(self):
        self.build()
        for changes in (dict(anchor=False), dict(factors=('a', 'a')), dict(factors=('arm', 'a')),
                        dict(average_over=None), dict(average_over=('future', 'turn', 'stay', 'jump')),
                        dict(majority='either'), dict(anchor=10)):
            with self.subTest(changes), self.assertRaises(v1.Error):
                self.read(**changes)
        next(self.outputs.glob('*/values.json')).write_text('{}')
        with self.assertRaisesRegex(v1.Error, 'changed'):
            self.read()
