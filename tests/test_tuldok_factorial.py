"""Four matched fits form one observation of the interaction."""
import json
import unittest

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import study_runs, v1
from tuldok_project.errors import ProjectError

FACTORS = [('teacher', 'local', 'frame'), ('scale', 1, 2)]


class CrossedTraining(BuildCase):
    def prepare(self, drift=False):
        subjects = []
        # Subject names reveal neither cell nor seed.
        for i, (seed, a, b) in enumerate([(s, a, b) for a in (1, 0) for s in (5, 3) for b in (0, 1)]):
            recipe = json.loads((self.folder/'recipes/fit-a.json').read_text())
            name = f'trial-{i}'
            command = recipe['run']
            del command['settings_file']
            command['settings'] = dict(seed=seed, teacher=('local', 'frame')[a], scale=b+1,
                                       steps=3 if drift and i == 0 else 4, private='hidden-value')
            (self.folder/'recipes'/f'{name}.json').write_text(json.dumps(recipe))
            subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/weights.json'))
        self.edit('benchmarks/score', lambda doc: doc.update(subjects=subjects))
        script = self.code/'score.py'
        script.write_text(script.read_text().replace("constant = json.load(handle)['constant']",
                                                      "settings = json.load(handle)['settings']").replace(
            'error = abs(number - constant)', """a = int(settings['teacher'] == 'frame')
    b = settings['scale'] - 1
    error = 10 + a*settings['seed'] + 2*b - a*b*(settings['seed']-1)"""))
        self.commit('Known paired interactions with opposite subject order')
        self.build_all()

    def test_effects_without_new_runs(self):
        self.prepare()
        runs = self.runs()
        report = v1.factorial(self.folder, 'score', 'error', FACTORS)
        self.assertEqual([row['seed'] for row in report['seeds']], [3, 5])
        self.assertEqual(report['cells'], [10, 14, 12, 13])
        estimates = report['effects']
        self.assertEqual(estimates['first']['mean'], 2.5)
        self.assertEqual(estimates['second']['mean'], 0.5)
        interaction = estimates['interaction']
        self.assertEqual(interaction['mean'], -3)
        self.assertEqual(interaction['interval']['degrees_of_freedom'], 1)
        self.assertAlmostEqual(interaction['interval']['low'], -15.70620473617)
        args = ('factorial', self.folder, 'benchmarks/score', 'error',
                '--factor', 'teacher', 'local', 'frame', '--factor', 'scale', '1', '2')
        response = run(*args, '--json')
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertEqual(json.loads(response.stdout), report)
        self.assertNotIn('hidden-value', response.stdout)
        self.assertIn('Interaction', run(*args).stdout)
        self.assertEqual(self.runs(), runs)
        with self.assertRaisesRegex(ProjectError, 'level'):
            v1.factorial(self.folder, 'score', 'error', [FACTORS[0], ('scale', True, 2)])
        self.edit('recipes/trial-1', lambda doc: doc['run']['settings'].update(steps=9))
        self.commit('Invalidate one arm')
        with self.assertRaisesRegex(ProjectError, 'current'):
            v1.factorial(self.folder, 'score', 'error', FACTORS)

    def test_one_other_setting_changed(self):
        self.prepare(drift=True)
        with self.assertRaisesRegex(ProjectError, 'beyond'):
            v1.factorial(self.folder, 'score', 'error', FACTORS)


class FixedPanel(unittest.TestCase):
    def setUp(self):
        self.panels = []
        for seed in (2, 7):
            for cell in range(4):
                fit = dict(seed=seed, cell=cell, continued=False, residual_sha256='same')
                evidence = dict(subject=f'fit-{cell}-{seed}', fit=fit, training_runs=[f'{cell}-{seed}'])
                # One of two equally weighted cases has two readings. The second
                # setting changes only that case, by two at both levels of the first.
                x = float(2**53)
                values = (x+2, x+2, x) if cell >= 2 else (x, x, x)
                keys = [('a', (('branch', 'x'),)), ('a', (('branch', 'y'),)), ('b', ())]
                rows = {key: (value, None) for key, value in zip(keys, values, strict=True)}
                self.panels.append(study_runs.Panel(evidence, rows))

    def compare(self):
        from tuldok_project import uncertainty
        pairs = list(zip(self.panels[:4], self.panels[4:], strict=True))
        return uncertainty.factorial(study_runs.Study(dict(cases=dict(count=2)), pairs), FACTORS)

    def test_small_change_before_rounding_case_means(self):
        result = self.compare()
        self.assertEqual(result['effects']['second'], dict(mean=1, interval=None))
        self.assertEqual(result['effects']['interaction'], dict(mean=0, interval=None))

    def test_missing_or_null(self):
        del self.panels[1].rows['b', ()]
        with self.assertRaises(ProjectError):
            self.compare()
        self.panels[1].rows['b', ()] = (None, 'failed')
        with self.assertRaises(ProjectError):
            self.compare()

    def test_common_missing_case(self):
        for panel in self.panels:
            del panel.rows['b', ()]
        with self.assertRaises(ProjectError):
            self.compare()

    def test_shared_fit_or_continuation(self):
        self.panels[-1].evidence['training_runs'].append('0-2')
        with self.assertRaisesRegex(ProjectError, 'Shared'):
            self.compare()
        self.panels[-1].evidence['training_runs'].pop()
        self.panels[-1].evidence['fit']['continued'] = True
        with self.assertRaisesRegex(ProjectError, 'uncontinued'):
            self.compare()

    def test_duplicate_and_missing_cells(self):
        self.panels[2].evidence['fit']['cell'] = 0
        with self.assertRaisesRegex(ProjectError, 'Duplicate.*seed 2.*fit-0-2.*fit-2-2.*same recorded design'):
            self.compare()
        self.panels[2].evidence['fit']['seed'] = 42
        with self.assertRaisesRegex(ProjectError, 'Missing'):
            self.compare()

    def test_invalid_selection(self):
        from tuldok_project import uncertainty
        for levels in (None, [], FACTORS[:1], FACTORS*2, [FACTORS[0]]*2,
                       *[[FACTORS[0], ('x', *pair)] for pair in [(1, 1), (True, 2), (1., float('inf')), ([], [])]],
                       [FACTORS[0], ('seed', 1, 2)]):
            with self.subTest(levels=levels), self.assertRaises(ProjectError):
                uncertainty.factor_options(levels)
