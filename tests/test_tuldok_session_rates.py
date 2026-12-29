"""Session throughput comparisons on published measurements and real project runs."""
import json
from pathlib import Path
import unittest

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import study_runs, uncertainty, v1
from tuldok_project.errors import ProjectError

DATA = Path(__file__).resolve().parents[1]/'docs/plans/single-computer-ai-research'


def study(a, b, better='higher'):
    def panel(name, measurements):
        rows = {('work', (('round', str(i)), ('pass', str(j)))): (v, 'missing' if v is None else None)
                for i, group in enumerate(measurements, 1)
                for j, v in enumerate(group if isinstance(group, list) else [group])}
        return study_runs.Panel(dict(run=name, training_runs=[]), rows)
    return study_runs.Study(dict(cases={}, metric=dict(better=better)), [(panel('a', a), panel('b', b))])


def report(data, *, rate_floor=(.9, 3), **options):
    return uncertainty.analyse(data, unit='session', group_by=['round'], rate_floor=rate_floor, **options)


class SessionRates(unittest.TestCase):
    def test_reproduce_gpu_decisions_from_raw_trial_windows(self):
        for file, field in [('b7-transport', 'windows'), ('b8-images', 'images'), ('b9-decoder', 'tokens')]:
            saved = json.loads((DATA/(file+'.json')).read_bytes())
            rates = {'tuldok': [], 'direct': [], 'dvc': []}
            for row in saved['trials']:
                rates[row['engine']].append(row['fit']['timed_'+field]/row['fit']['seconds'])
            expected = saved['summary']
            self.assertEqual(rates, expected[field+'_per_second'])
            data = study(rates['direct'], rates['tuldok'])
            base = report(data, rate_floor=None)
            result = report(data)
            measured = result.pop('rates')
            self.assertEqual(result, base)
            self.assertAlmostEqual(measured['median_ratio'], expected['ratio'], delta=1e-12)
            self.assertIs(measured['median_met'], expected['passed'])
            self.assertIs(measured['all_met'], not expected['below_target'])
            self.assertIs(measured['higher_median'], expected['ratio'] > 1)
            self.assertEqual(sorted(int(r['session']) for r in measured['examples'] if not r['met']),
                             expected['below_target'])
            for row in measured['examples']:
                self.assertAlmostEqual(row['ratio'], expected['rounds'][int(row['session'])-1], delta=1e-12)

    def test_ratio_of_medians_with_repeats_and_limited_display(self):
        data = study([[100]*5, 200, 400], [[80, 100, 90, 100, 80], 160, 380])
        rates = report(data, limit=1)['rates']
        self.assertEqual((rates['median_ratio'], rates['median_met'], rates['below']), (.8, False, 1))
        self.assertEqual([e['session'] for e in rates['examples']], ['2'])
        self.assertTrue(rates['truncated'])
        tied = report(study([10]*3, [9]*3))['rates']
        self.assertTrue(tied['median_met'] and tied['all_met'])
        self.assertFalse(report(study([10]*3, [10]*3))['rates']['higher_median'])

    def test_missing_and_partial_sessions_prevent_passing(self):
        for data in (study([10]*2, [9]*2), study([10]*3, [9]*2),
                     study([10, 10, [10, 10]], [9, 9, [1, None]])):
            summary = report(data, limit=1)
            self.assertEqual(summary['status'], 'incomplete')
            self.assertIsNone(summary['interval'])
            result = summary['rates']
            self.assertEqual(result['measured'], 2)
            for key in ['all_met', 'median_ratio', 'median_met', 'higher_median']:
                self.assertIsNone(result[key])
        result = report(study([10]*3, [11, None, 8]))['rates']
        self.assertFalse(result['all_met'])
        self.assertIsNone(result['median_met'])
        self.assertEqual(result['examples'][0]['session'], '3')

    def test_invalid_input(self):
        for value in (True, .9, ('0.9', 2), (10**400, 2), (.9, True), (float('inf'), 2), (.9, 20001), (0, 2)):
            with self.assertRaises(ProjectError):
                report(study([1], [1]), rate_floor=value)
        for data in (study([1], [1], 'lower'), study([0], [10]), study([1], [[-1, 3]]),
                     study([1e-303], [1e300]), study([1e300], [1e-303])):
            with self.assertRaises(ProjectError):
                report(data)
        with self.assertRaises(ProjectError):
            uncertainty.analyse(study([1], [1]), unit='case', rate_floor=(.9, 2))


class ProjectRates(BuildCase):
    def test_current_products_without_rebuild(self):
        def rates(doc):
            doc['metrics'].append(dict(id='rate', title='Windows per second', better='higher'))
            doc['summary'] = {'group_by': ['round']}
        self.edit('benchmarks/score', rates)
        saved = json.loads((DATA/'b7-transport.json').read_bytes())['summary']['windows_per_second']
        score = (self.code/'score.py').read_text()
        self.write_code('score.py', score.replace("metric = 'unknown-metric'", f"""
values = [dict(row, group={{'round': '1'}}) for row in values]
rates = {saved!r}['direct' if arguments.name == 'zero' else 'tuldok']
values.extend(dict(case='case-0', metric='rate', value=v, group={{'round': str(i)}})
              for i, v in enumerate(rates, 1))
metric = 'unknown-metric'"""))
        self.commit('Replay the transport timings')
        self.build_all()
        runs = self.runs()
        ids = {row['subject']: row['run_id'] for row in self.products('benchmarks/score')}
        pair = [ids['zero'], ids['fit-a']]
        options = dict(unit='session', group_by=['round'], limit=1)
        result = v1.uncertainty(self.folder, 'rate', [pair], rate_floor=(.9, 3), **options)
        args = ['uncertainty', self.folder, 'rate', '--pair', *pair, '--unit', 'session',
                '--group-by', 'round', '--limit', '1', '--rate-floor', '.90', '3']
        cli = run(*args, '--json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), result)
        self.assertTrue(result['rates']['median_met'])
        self.assertFalse(result['rates']['all_met'])
        text = run(*args).stdout
        self.assertIn('Median floor met', text)
        self.assertIn('Session 2', text)
        self.assertIn('below floor', text)
        missing = run(*args[:-1], '4', '--require-interval', '--json')
        self.assertEqual(missing.returncode, 3)
        self.assertIsNone(json.loads(missing.stdout)['rates']['median_met'])
        self.assertEqual(run(*args[:-1], '3.5').returncode, 2)
        self.assertEqual(run(*args, '--rate-floor', '1', '3').returncode, 2)
        self.assertEqual(self.runs(), runs)
