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
