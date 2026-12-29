"""Session throughput and cost comparisons on published measurements and real project runs."""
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


def costs(a, b, *, ceiling=(.9, 3), **options):
    return uncertainty.analyse(study(a, b, 'lower'), unit='session', group_by=['round'],
                               cost_ceiling=ceiling, **options)


class SessionCosts(unittest.TestCase):
    def test_reject_conflicting_options_before_loading_a_project(self):
        with self.assertRaisesRegex(ProjectError, 'either a rate floor or a cost ceiling'):
            v1.uncertainty('absent', 'time', [('left', 'right')], unit='session',
                           group_by=['round'], rate_floor=(.9, 3), cost_ceiling=(.9, 3))

    def test_reproduce_all_checkpoint_comparisons_against_each_control(self):
        for name, record in json.loads((DATA/'b12-restarts.json').read_bytes()).items():
            for metric, saved in record['summary'].items():
                with self.subTest(model=name, metric=metric):
                    observations = {key: [row[key][metric] for row in record['rounds']]
                                    for key in ('pytorch', 'accelerate', 'tuldok')}
                    ratios = []
                    for engine in ('pytorch', 'accelerate'):
                        a, b = observations[engine], observations['tuldok']
                        report = costs(a, b)
                        summary = report.pop('costs')
                        self.assertEqual(report, costs(a, b, ceiling=None))
                        self.assertAlmostEqual(summary['median_ratio'], saved['tuldok']/saved[engine], delta=1e-12)
                        self.assertEqual(summary['lower_median'], saved['tuldok'] < saved[engine])
                        self.assertEqual(summary['above'], sum(y/x > .9 for x, y in zip(a, b)))
                        self.assertEqual(summary['median_met'], summary['median_ratio'] <= .9)
                        ratios.append(summary['median_ratio'])
                    self.assertAlmostEqual(max(ratios), saved['ratio'], delta=1e-12)

    def test_median_costs_with_repeats_tie_and_worst_first(self):
        result = costs([[10, 10], 30], [[8, 10], 27], ceiling=(.9, 2))['costs']
        self.assertTrue(result['all_met'] and result['median_met'] and result['lower_median'])
        result = costs([100, 200, 400], [100, 180, 100], limit=1)['costs']
        self.assertEqual(result['median_ratio'], .5)
        self.assertTrue(result['median_met'] and result['truncated'])
        self.assertFalse(result['all_met'])
        self.assertEqual(result['examples'][0]['session'], '1')
        self.assertFalse(costs([1]*3, [1]*3, ceiling=(1, 3))['costs']['lower_median'])

    def test_withhold_partial_and_absent_rounds_but_keep_measured_misses(self):
        for a, b in [([1, 1], [1, .5]), ([1, 1, 1], [1, .5]), ([1, 1, [2, 2]], [1, .5, [1, None]])]:
            report = costs(a, b)
            self.assertEqual(report['status'], 'incomplete')
            self.assertIsNone(report['interval'])
            result = report['costs']
            self.assertEqual(result['measured'], 2)
            self.assertIs(result['all_met'], False)
            for key in ('median_ratio', 'median_met', 'lower_median'):
                self.assertIsNone(result[key])
        self.assertIsNone(costs([10]*2, [1]*2)['costs']['all_met'])

    def test_refuse_invalid_bounds_and_misdirected_costs(self):
        for value in [(True, 1), (1, False), (0, 3), (float('nan'), 3), (.9, 0), (.9, 20001), []]:
            with self.assertRaises(ProjectError):
                costs([1], [2], ceiling=value)
        for a, b in [(1, 0), (-2, 1), (1e-303, 1e300), (1e300, 1e-303)]:
            with self.assertRaises(ProjectError):
                costs([a], [b])
        with self.assertRaises(ProjectError):
            report(study([1], [2]), cost_ceiling=(.9, 1), rate_floor=None)
        with self.assertRaises(ProjectError):
            costs([1], [2], rate_floor=(.9, 1))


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
for row in values:
    if row['metric'] == 'seconds':
        row['value'] = 9 if arguments.name == 'fit-a' else 10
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
        costs = [*args[:2], 'seconds', *args[3:-3], '--cost-ceiling', '1.0', '1']
        expected = v1.uncertainty(self.folder, 'seconds', [pair], cost_ceiling=(1., 1), **options)
        self.assertEqual(json.loads(run(*costs, '--json').stdout), expected)
        self.assertIn('Median ceiling', run(*costs).stdout)
        self.assertEqual(run(*costs, '--cost-ceiling', '1', '1').returncode, 2)
        self.assertEqual(run(*costs, '--rate-floor', '1', '1').returncode, 2)
        self.assertEqual(self.runs(), runs)
