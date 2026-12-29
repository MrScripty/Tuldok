"""Known balanced designs and refusal cases for paired sample sensitivity."""
import json
import math
from pathlib import Path
import unittest

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, sample_sensitivity, study_runs, v1
from tuldok_project.errors import ProjectError


def design():
    def panel(fit, side):
        key = side + str(fit)
        evidence = dict(run=key, training_runs=[key],
                        fit=dict(run=key, seed=fit, design_sha256=side, continued=False))
        rows = {}
        for s in (-1, 1):
            for c in (-1, 1):
                gap = (1 + 2*fit + 3*s + 4*c + 5*fit*s + 6*fit*c + 7*s*c + 8*fit*s*c)
                # Unequal numbers of readings per case must leave both cases equally weighted.
                for i in range(2+c):
                    group = (('calibration', str(s)), ('repeat', str(i)))
                    offset = (gap + i - (1+c)/2) if side == 'candidate' else 0
                    rows[str(c), group] = (50 + offset, None)
        return study_runs.Panel(evidence, rows)

    return study_runs.Study(dict(metric=dict(better='lower'), cases=dict(count=2)),
                            [(panel(f, 'baseline'), panel(f, 'candidate')) for f in (-1, 1)])


def analyse(study, samples=('-1', '1'), key='calibration'):
    return sample_sensitivity.analyse(study, key, samples)


class Sensitivity(unittest.TestCase):
    def test_orthogonal_effects_and_interactions_on_the_case_means(self):
        report = analyse(design())
        self.assertEqual(report['counts'], dict(pairs=2, samples=2, cases=2))
        self.assertEqual(report['comparison']['units'], 2)
        self.assertEqual(report['comparison']['estimate']['difference'], 1)
        self.assertAlmostEqual(report['comparison']['interval']['high'], 1 + 2 * 12.706204736)
        self.assertTrue(report['ranking_reversal'])
        self.assertEqual(report['wins'], dict(baseline=1, candidate=1, ties=0))
        a, b = report['samples']
        self.assertEqual((a['difference'], b['difference']), (-2, 4))
        self.assertEqual((a['winner'], b['winner']), ('candidate', 'baseline'))
        self.assertEqual(a['by_pair'], [1, -5])
        self.assertEqual(b['by_pair'], [-3, 11])
        expected = dict(fit=2, sample=3, case=4, fit_sample=5, fit_case=6, sample_case=7, fit_sample_case=8)
        self.assertEqual(report['rms'].keys(), expected.keys())
        for key, value in expected.items():
            self.assertAlmostEqual(report['rms'][key], value, delta=1e-12)

    def test_order_and_direction_do_not_change_arithmetic(self):
        data = design()
        data.benchmark['metric']['better'] = 'higher'
        data.pairs.reverse()
        result = analyse(data, ['1', '-1'])
        self.assertEqual(result['samples'][0]['label'], '1')
        self.assertEqual(result['samples'][0]['winner'], 'candidate')
        self.assertEqual(result['samples'][0]['by_pair'], [11, -3])
        self.assertEqual(result['rms'], analyse(design())['rms'])

    def test_ties_are_neutral_and_shared_fits_never_get_an_interval(self):
        data = design()
        for a, b in data.pairs:
            b.rows.update(a.rows)
            b.evidence['training_runs'].append('shared')
        result = analyse(data)
        self.assertFalse(result['ranking_reversal'])
        self.assertEqual(result['wins']['ties'], 2)
        self.assertEqual(set(result['rms'].values()), {0})
        self.assertEqual(result['comparison']['status'], 'descriptive')
        self.assertIsNone(result['comparison']['interval'])
        self.assertEqual(result['comparison']['shared_training_runs'], ['shared'])

    def test_declare_all_samples_and_never_silently_drop_a_reading(self):
        for samples in [None, 'ab', ['1'], ['1', '1'], ['1', 2], ['1', ''], ['1', ' x'],
                        ['1', '-1', '3'], ['2', '3'], list(map(str, range(65)))]:
            with self.subTest(samples=samples), self.assertRaises(ProjectError):
                analyse(design(), samples)
        for key in ['missing', 'bad key', None, []]:
            with self.subTest(key=key), self.assertRaises(ProjectError):
                analyse(design(), key=key)
        data = design()
        for a, b in data.pairs:
            for panel in (a, b):
                del panel.rows['1', (('calibration', '1'), ('repeat', '0'))]
        with self.assertRaisesRegex(ProjectError, 'sample.*1.*case'):
            analyse(data)

    def test_misaligned_seed_panels_and_nulls_never_produce_sensitivity(self):
        for problem in ('null', 'absent', 'case', 'repeat'):
            data = design()
            a, b = data.pairs[-1]
            key = next(iter(a.rows))
            if problem == 'null':
                b.rows[key] = None, 'failed'
            elif problem == 'absent':
                del b.rows[key]
            elif problem == 'case':
                data.benchmark['cases']['count'] = 3
            else:
                for panel in (a, b):
                    panel.rows[key[0], (('calibration','-1'),('repeat','bad'))] = panel.rows.pop(key)
            with self.subTest(problem=problem), self.assertRaises(ProjectError):
                analyse(data)

    def test_inference_stays_conditional_on_shared_samples(self):
        data = design()
        data.pairs[1][1].evidence['fit']['seed'] = -1
        result = analyse(data)
        self.assertIsNone(result['comparison']['interval'])
        self.assertTrue(result['comparison']['issues'])
        self.assertTrue(math.isfinite(result['rms']['sample']))

    def test_require_case_count_direction_and_representable_results(self):
        for field in ('count', 'better', 'scale'):
            data = design()
            if field == 'count':
                data.benchmark['cases'].clear()
            elif field == 'better':
                data.benchmark['metric'].clear()
            else:
                for a, b in data.pairs:
                    for key in a.rows:
                        a.rows[key], b.rows[key] = (-1e308, None), (1e308, None)
            with self.subTest(field=field), self.assertRaises(ProjectError):
                analyse(data)


class Managed(BuildCase):
    def test_cli_exposes_descriptive_reversal_and_verifies_old_runs(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary=dict(group_by=['calibration'])))
        score = (self.code / 'score.py').read_text()
        self.write_code('score.py', score.replace("metric = 'unknown-metric'", """
values = [dict(v, group={'calibration': label}, value=(10 if arguments.name=='zero' else n))
          for v in values for label, n in [('early', 8), ('late', 11)]]
metric = 'unknown-metric'"""))
        self.commit('Record two calibration choices for each case.')
        self.assertTrue(self.build('benchmarks/score')['ok'])
        subjects = {item['subject']: item['run_id'] for item in self.products('benchmarks/score')}
        pair = [subjects['zero'], subjects['fit-a']]
        args = ('sample-sensitivity', self.folder, 'error', '--pair', *pair, '--field', 'calibration',
                '--samples', 'early', 'late')
        check = v1.sample_sensitivity(self.folder, 'error', [pair], field='calibration', samples=['early', 'late'])
        self.assertEqual(check['format'], v1.capabilities()['sample_sensitivity']['format'])
        self.assertEqual(check['comparison']['status'], 'descriptive')
        self.assertEqual(check['comparison']['estimate']['difference'], -0.5)
        self.assertEqual([row['difference'] for row in check['samples']], [-2, 1])
        self.assertIsNone(check['comparison']['interval'])
        text = run(*args)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('ranking reverses', text.stdout)
        structured = run(*args, '--require-interval', '--json')
        self.assertEqual(structured.returncode, 3, structured.stderr)
        self.assertEqual(json.loads(structured.stdout), check)
        with self.opened() as project:
            path = Path(builds.inspection_product(project, pair[1])['directory']) / 'values.json'
        path.chmod(0o644)
        path.write_bytes(path.read_bytes().replace(b'early', b'other'))
        damaged = run(*args, '--json')
        self.assertEqual(damaged.returncode, 1, damaged.stderr)
        self.assertIn('Cannot verify run', damaged.stderr)
        self.assertFalse(damaged.stdout)
