"""Eight related fits give one observation of each conditional effect per seed."""
import json
import unittest

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import study_runs, uncertainty, v1
from tuldok_project.errors import ProjectError

FACTORS = [('arm', 'off', 'on'), ('width', 0, 1), ('amount', 0, 1)]


class ThreeFactors(BuildCase):
    def test_all_cells_and_effects_from_verified_fits(self):
        subjects = []
        for i in range(16):
            seed, cell = (5, 3)[i % 2], 7-i//2
            recipe = json.loads((self.folder/'recipes/fit-a.json').read_text())
            name = f'model-{i}'
            command = recipe['run']
            del command['settings_file']
            command['settings'] = dict(seed=seed, steps=4, scale=2, arm=('off', 'on')[cell & 1],
                                       width=(cell >> 1) & 1, amount=cell >> 2)
            (self.folder/'recipes'/f'{name}.json').write_text(json.dumps(recipe))
            subjects.append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/weights.json'))
        self.edit('benchmarks/score', lambda doc: doc.update(subjects=subjects))
        script = self.code/'score.py'
        script.write_text(script.read_text().replace("constant = json.load(handle)['constant']",
                                                      "cfg = json.load(handle)['settings']").replace(
            'error = abs(number - constant)', """a, b, c = int(cfg['arm'] == 'on'), cfg['width'], cfg['amount']
    error = 10 + a*cfg['seed'] + 2*b + 3*c + 4*a*b + 5*a*c + 6*b*c + cfg['seed']*a*b*c"""))
        self.commit('Eight cells with known nonzero effects.')
        self.build_all()
        before = self.runs()
        report = v1.factorial(self.folder, 'score', 'error', FACTORS)
        self.assertEqual(report['cells'], [10, 14, 12, 20, 13, 22, 21, 38])
        self.assertEqual([row['seed'] for row in report['seeds']], [3, 5])
        for row in report['seeds']:
            self.assertEqual([p['fit']['cell'] for p in row['evidence']], list(range(8)))
            self.assertEqual(row['interaction'], row['seed'])
        result = {k: v['mean'] for k, v in report['effects'].items()}
        self.assertEqual(result, dict(first=9.5, second=8, third=9.5, interaction=4,
                                      first_second=6, first_third=7, second_third=8,
                                      first_second_at_before=4, first_second_at_after=8,
                                      first_third_at_before=5, first_third_at_after=9,
                                      second_third_at_before=6, second_third_at_after=10))
        self.assertEqual(report['effects']['interaction']['interval']['degrees_of_freedom'], 1)
        args = ('factorial', self.folder, 'score', 'error', '--factor', 'arm', 'off', 'on',
                '--factor', 'width', '0', '1', '--factor', 'amount', '0', '1')
        response = run(*args, '--json')
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertEqual(json.loads(response.stdout), report)
        self.assertIn('arm × width at amount=0', run(*args).stdout)
        self.assertEqual(self.runs(), before)
        self.edit('recipes/model-5', lambda d: d['run']['settings'].update(steps=5))
        self.commit('One of the eight cells changed.')
        with self.assertRaisesRegex(ProjectError, 'current'):
            v1.factorial(self.folder, 'score', 'error', FACTORS)


class ThreeFactorArithmetic(unittest.TestCase):
    def test_repeated_name_including_second(self):
        with self.assertRaises(ProjectError):
            uncertainty.factor_options(FACTORS[:2]+[FACTORS[1]])

    def test_average_cases_after_subtracting_exact_readings(self):
        panels = []
        for seed in (1, 2):
            for cell in range(8):
                fit = dict(seed=seed, cell=cell, continued=False, residual_sha256='same')
                evidence = dict(subject=f'fit-{seed}-{cell}', fit=fit, training_runs=[f'{seed}/{cell}'])
                x = 2.**53
                rows = {('b', ()): (x, None)}
                rows.update({('a', (('branch', k),)): (x+2 if cell == 7 else x, None) for k in ('1', '2')})
                panels.append(study_runs.Panel(evidence, rows))
        study = study_runs.Study(dict(cases=dict(count=2)), list(zip(panels[:8], panels[8:], strict=True)))
        result = uncertainty.factorial(study, FACTORS)
        self.assertEqual(result['effects']['interaction'], dict(mean=1, interval=None))
        self.assertEqual(result['effects']['first']['mean'], .25)
        panels[0].evidence['fit'].update(cell=1, residual_sha256='private-digest')
        with self.assertRaisesRegex(ProjectError, 'Duplicate.*seed 1.*fit-1-0.*fit-1-1') as caught:
            uncertainty.factorial(study, FACTORS)
        message = str(caught.exception)
        self.assertIn('differ beyond the selected factors', message)
        self.assertNotIn('private-digest', message)
        self.assertNotIn('both settings', message)
        panels[0].evidence['fit'].update(cell=0, seed=3, residual_sha256='same')
        with self.assertRaisesRegex(ProjectError, 'Missing'):
            uncertainty.factorial(study, FACTORS)
