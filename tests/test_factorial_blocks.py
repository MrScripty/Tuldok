"""Repeated streams and readouts are descriptive, not independent training seeds."""
from itertools import product
import json
import unittest

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import study_runs, uncertainty, v1
from tuldok_project.errors import ProjectError

FACTORS = [('arm', 'off', 'on'), ('width', 1, 2)]
BLOCK = ('stream', 3, 5)


class FactorialBlocks(unittest.TestCase):
    def setUp(self):
        self.panels = []
        for seed, cell in product((5, 3), reversed(range(8))):
            fit = dict(seed=seed, cell=cell, continued=False, residual_sha256='same')
            evidence = dict(fit=fit, training_runs=[f'{seed}-{cell}'])
            rows = {}
            for case, method in product(('a', 'b'), ('left', 'right')):
                value = (seed + 2*(cell // 4)) * (1 if method == 'left' else -1) if cell % 4 == 3 else 0
                for future in ('x', 'y') if case == 'a' else ('x',):
                    key = (case, (('future', future), ('method', method)))
                    rows[key] = (value if case == 'a' else 0, None)
            self.panels.append(study_runs.Panel(evidence, rows))
        self.study = study_runs.Study(dict(cases=dict(count=2)), list(zip(self.panels[::2], self.panels[1::2])))

    def report(self):
        return uncertainty.factorial(self.study, FACTORS, block=BLOCK, group_by='method')

    def test_complete_within_seed_effects_keep_evidence(self):
        report = self.report()
        self.assertEqual(report['status'], 'descriptive')
        self.assertEqual([(b['seed'], b['level']) for b in report['blocks']], list(product((3, 5), repeat=2)))
        self.assertNotIn('"interval":', json.dumps(report))
        for row in report['blocks']:
            start = 4 if row['level'] == 5 else 0
            self.assertEqual([e['fit']['cell'] for e in row['evidence']], list(range(start, start+4)))
            left, right = row['groups']
            self.assertEqual([left['label'], right['label']], ['left', 'right'])
            self.assertEqual([left['readings_per_fit'], right['readings_per_fit']], [3, 3])
            change = (row['seed'] + row['level'] - 3)/2
            self.assertEqual(left['cells'], [0, 0, 0, change])
            self.assertEqual(left['effects']['interaction'], change)
            self.assertEqual(right['effects']['interaction'], -change)

    def test_three_factor_main_effect_can_hide_a_conditional_reversal(self):
        # The head helps at three initial states but hurts at the starting state.
        panels = []
        for seed, cell in product((3, 5), range(16)):
            fit = dict(seed=seed, cell=cell, continued=False, residual_sha256='same')
            evidence = dict(fit=fit, training_runs=[f'{seed}-{cell}'])
            stream = 1 if cell < 8 else -1
            change = (2 if cell % 4 == 0 else -6) * stream if cell & 4 else 0
            readings = {('x', (('method', label),)): (10 + change * sign, None)
                        for label, sign in [('left', 1), ('right', -1)]}
            panels.append(study_runs.Panel(evidence, readings))
        study = study_runs.Study(dict(cases=dict(count=1)), list(zip(panels[::2], panels[1::2])))
        report = uncertainty.factorial(study, [*FACTORS, ('head', 3, 5)], block=BLOCK, group_by='method')
        for block in report['blocks']:
            scale = 1 if block['level'] == 3 else -1
            for row in block['groups']:
                sign = scale if row['label'] == 'left' else -scale
                self.assertEqual(row['cells'][4] - row['cells'][0], 2*sign)
                self.assertEqual(row['effects']['third'], -4*sign)
                self.assertEqual(row['effects']['interaction'], 8*sign)

    def test_separate_group_without_extra_setting(self):
        panels = [p for p in self.panels if p.evidence['fit']['cell'] < 4]
        self.study.pairs = list(zip(panels[::2], panels[1::2]))
        report = uncertainty.factorial(self.study, FACTORS, group_by='method')
        self.assertEqual([b['level'] for b in report['blocks']], [None, None])
        self.assertEqual(report['blocks'][0]['groups'][1]['effects']['interaction'], -1.5)

    def test_do_not_let_splitting_hide_inconsistent_coverage(self):
        key = next(iter(self.panels[-1].rows))
        value = self.panels[-1].rows.pop(key)
        with self.assertRaisesRegex(ProjectError, 'same panel'):
            self.report()
        self.panels[-1].rows[key] = (None, 'missing')
        with self.assertRaisesRegex(ProjectError, 'Missing measurement'):
            self.report()
        self.panels[-1].rows[key] = value
        for panel in self.panels:
            del panel.rows[key]
        with self.assertRaisesRegex(ProjectError, 'same cases'):
            self.report()

    def test_missing_field_and_excess_labels(self):
        for panel in self.panels:
            panel.rows['a', ()] = (1, None)
        with self.assertRaisesRegex(ProjectError, 'method'):
            self.report()
        for panel in self.panels:
            panel.rows = {(case, (('method', str(n)),)): (1, None)
                          for case in ('a', 'b') for n in range(17)}
        with self.assertRaisesRegex(ProjectError, '16'):
            self.report()

    def test_block_cannot_relax_fit_or_design_checks(self):
        last = self.panels[-1].evidence
        last['fit']['residual_sha256'] = 'different'
        with self.assertRaisesRegex(ProjectError, 'beyond'):
            self.report()
        last['training_runs'] = self.panels[0].evidence['training_runs']
        with self.assertRaisesRegex(ProjectError, 'Shared'):
            self.report()

    def test_invalid_options_before_database(self):
        for block in [('arm', 3, 5), ('seed', 3, 5), ('stream', True, 1), ('stream', 1, 1), ()]:
            with self.assertRaises(ProjectError):
                v1.factorial('absent', 'score', 'error', FACTORS, block=block)
        with self.assertRaises(ProjectError):
            v1.factorial('absent', 'score', 'error', FACTORS, group_by=['method'])


class BlockedFits(BuildCase):
    def test_verified_products_with_repeated_seed(self):
        subjects = []
        for i, (seed, stream, arm, width) in enumerate(product((5, 3), (3, 5), ('off', 'on'), (1, 2))):
            recipe = json.loads((self.folder/'recipes/fit-a.json').read_text())
            name = f'model-{i}'
            settings = dict(seed=seed, steps=4, scale=2, arm=arm, width=width, stream=stream)
            del recipe['run']['settings_file']
            recipe['run']['settings'] = settings
            (self.folder/'recipes'/f'{name}.json').write_text(json.dumps(recipe))
            subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/weights.json'))
        self.edit('benchmarks/score', lambda doc: doc.update(subjects=subjects))
        self.commit('Two streams per seed')
        self.build_all()
        before = self.runs()
        with self.assertRaisesRegex(ProjectError, 'Duplicate cell'):
            v1.factorial(self.folder, 'score', 'error', FACTORS)
        report = v1.factorial(self.folder, 'score', 'error', FACTORS, block=BLOCK)
        self.assertEqual(report['blocks'][0]['evidence'][1]['subject'], 'model-10')
        args = ('factorial', self.folder, 'score', 'error', '--factor', 'arm', 'off', 'on',
                '--factor', 'width', '1', '2', '--block', 'stream', '3', '5')
        reply = run(*args, '--json')
        self.assertEqual(reply.returncode, 0, reply.stderr)
        self.assertEqual(json.loads(reply.stdout), report)
        text = run(*args).stdout
        self.assertIn('No pooled estimates or intervals', text)
        self.assertIn('averages over the other factors', text)
        self.assertIn('stream', text)
        self.assertEqual([line.split()[:2] for line in text.splitlines() if line.startswith(('3 ', '5 '))],
                         [['3', '3'], ['3', '5'], ['5', '3'], ['5', '5']])
        self.assertEqual(run(*args, '--block', 'stream', '3', '5').returncode, 2)
        with self.assertRaisesRegex(ProjectError, 'declared levels'):
            v1.factorial(self.folder, 'score', 'error', FACTORS, block=('stream', 3, 4))
        self.assertEqual(self.runs(), before)
