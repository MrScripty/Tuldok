"""Matched intervention designs with one fixed training stream."""
import hashlib
import math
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

    def test_crossed_comparisons_require_recorded_links_on_request(self):
        self.cells = {(a, b): a-b for a in (0, 1) for b in (0, 1)}
        self.build()
        args = ('compare-saved-switches', self.project, self.outputs, 'score', 'error',
                '--arms', 'arm', 'x', 'y', '--average-over', 'future', 'turn', 'stay')
        for selection in (('--factors', 'a', 'b', '--anchor', '0'), ('--grid', 'a', 'b')):
            for flag in (('--verify-inputs',), ('--expect-inventory', '0'*64),
                         ('--expect-inventory', '0'*64, '--expect-inventory', '1'*64)):
                with self.subTest(selection=selection, flag=flag):
                    cmd = run(*args, *selection, *flag, '--json', database=False)
                    self.assertEqual((cmd.returncode, cmd.stdout), (1, ''))
        for name in ('conditions', 'grid', 'switches'):
            spec = v1.capabilities()['offline_evidence']['compare_saved_'+name]
            self.assertTrue({'verify_inputs', 'expect_inventory'} <= spec['arguments']['properties'].keys())
            self.assertTrue({'verified_inputs', 'fit_inputs'} <= set(spec['optional_result_keys']))

    def test_verified_grid_and_switches_keep_the_same_cells(self):
        self.cells = {(a, b): a-b for a in (0, 1) for b in (0, 1)}
        self.build()
        path = self.outputs/'products.json'
        doc = json.loads(path.read_bytes())
        rows = doc['products']
        data = dict(reference='datasets/numbers', output='data', run_id='a'*32)
        links = {data['run_id']: {}}
        doc.update(format=saved_products.WITH_INPUTS, inputs=links)

        def add(edge):
            output = self.outputs/edge['run_id']
            output.mkdir()
            (output/'payload').write_text(edge['reference'])
            rows.append(dict(rows[0], reference=edge['reference'], subject='', run_id=edge['run_id'],
                             content_sha256=integrity.tree_digest(output)))

        for i, row in enumerate(rows.copy()):
            fit = dict(reference='recipes/'+row['subject'], output=None, run_id=f'{i+512:032x}')
            links[row['run_id']] = {'data': data, '{recipe}': fit}
            links[fit['run_id']] = dict(data=dict(data, output=None))
            add(fit)
        add(data)
        path.write_text(json.dumps(doc))
        pin = hashlib.sha256(path.read_bytes()).hexdigest()
        args = ('compare-saved-switches', self.project, self.outputs, 'score', 'error',
                '--arms', 'arm', 'x', 'y', '--average-over', 'future', 'turn', 'stay')
        for selection in (('--factors', 'a', 'b', '--anchor', '0'), ('--grid', 'a', 'b')):
            with self.subTest(selection=selection):
                original = json.loads(run(*args, *selection, '--json', database=False).stdout)
                report = json.loads(run(*args, *selection, '--expect-inventory', pin, '--json', database=False).stdout)
                self.assertEqual(len(report.pop('fit_inputs')['by_evaluation']), 8)
                self.assertEqual(report.pop('verified_inputs')['inventory_sha256'], pin)
                self.assertEqual(report, original)
                text = run(*args, *selection, '--verify-inputs', database=False).stdout
                self.assertIn('17 output trees', text)
                self.assertIn('independence unproven', text)
                self.assertNotIn('lineage unverified', text)

    def test_full_grid_preserves_pairing_and_classifies_reversals(self):
        self.cells = {(a, b): (2*a-1)*(b-4) for a in (0, 1) for b in (3, 4, 5)}
        self.build()
        report = v1.compare_saved_grid(self.project, self.outputs, 'score', 'error',
                                       arms=['arm', 'x', 'y'], factors=['a', 'b'],
                                       average_over=['future', 'turn', 'stay'])
        spec = v1.capabilities()['offline_evidence']['compare_saved_grid']
        self.assertEqual(set(report), set(spec['result_keys']))
        self.assertEqual(report['format'], spec['result_format'])
        self.assertEqual(report['levels'], [[0, 1], [3, 4, 5]])
        self.assertEqual([r['share'] for r in report['summary']['components']], [0., 0., 1.])
        self.assertEqual(report['summary']['changes'],
                         [dict(factor='a', pairs=3, reversals=2), dict(factor='b', pairs=6, reversals=2)])
        self.assertEqual(len(report['omissions']), 5)
        self.assertEqual(report['omissions'][0]['interaction_share'], 0.)
        self.assertEqual([c['gap'] for c in report['cells']], list(self.cells.values()))
        self.assertEqual(report['cells'][0]['candidate']['subject'], 'item-0')
        args = ('compare-saved-switches', self.project, self.outputs, 'score', 'error',
                '--arms', 'arm', 'x', 'y', '--grid', 'a', 'b', '--average-over', 'future', 'turn', 'stay')
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        self.assertIn('100.0%', run(*args, database=False).stdout)
        for extra in [('--anchor', '0'), ('--majority', 'increase'), ('--factors', 'a', 'b'), ('--grid', 'b', 'a')]:
            rejected = run(*args, *extra, '--json', database=False)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertEqual(rejected.stdout, '')

    def test_full_grid_refuses_incomplete_or_invalid_designs(self):
        self.build(grouped=False)
        for keys in [['a', 'b'], ['arm', 'b'], ['a', 'a'], ['a'], ['a', 'b', 'c', 'd', 'e'],
                     ['a', 'b', 'seed']]:
            with self.subTest(keys=keys), self.assertRaises(v1.Error):
                v1.compare_saved_grid(self.project, self.outputs, 'score', 'error',
                                      arms=['arm', 'x', 'y'], factors=keys)

    def test_shuffle_reference_matches_every_reassignment_on_rectangular_grid(self):
        from itertools import permutations, product
        from tuldok_project import saved_grid
        cells = list(product(range(2), range(3)))
        values = [4, 2, -3, 10, 1, -2]
        reports = [saved_grid.summarize(['a', 'b'], dict(zip(cells, order, strict=True)))
                   for order in permutations(values)]
        first = reports[0]
        self.assertEqual([r['degrees'] for r in first['components']], [1, 2, 2])
        for i, component in enumerate(first['components']):
            observed = math.fsum(r['components'][i]['share'] for r in reports) / len(reports)
            self.assertAlmostEqual(observed, component['shuffled_mean'])
        self.assertEqual(first['interaction_shuffled_mean'], 2/5)

    def test_three_and_four_way_orthogonal_components_and_constant_gap(self):
        from itertools import product
        from tuldok_project import saved_grid
        for n in (3, 4):
            factors = list('abcd'[:n])
            cells = list(product([-1, 1], repeat=n))
            gaps = {k: 7 + 2*k[0] + 3*k[0]*k[1] + 6*math.prod(k) for k in cells}
            report = saved_grid.summarize(factors, gaps)
            self.assertEqual(report['mean'], 7.)
            parts = {tuple(row['factors']): row['share'] for row in report['components']}
            self.assertAlmostEqual(parts[('a',)], 4/49)
            self.assertAlmostEqual(parts[('a', 'b')], 9/49)
            self.assertAlmostEqual(parts[tuple(factors)], 36/49)
            self.assertEqual(sum(v > 0 for v in parts.values()), 3)
            self.assertAlmostEqual(report['interaction_share'], 45/49)
            flat = saved_grid.summarize(factors, dict.fromkeys(cells, .1))
            self.assertIsNone(flat['interaction_share'])
            self.assertIsNone(flat['interaction_shuffled_mean'])
            self.assertTrue(all(r['share'] is None for r in flat['components']))
            tiny = saved_grid.summarize(factors, {k: k[1]*1e-280 for k in cells})
            self.assertEqual(tiny['components'][1]['share'], 1.)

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
