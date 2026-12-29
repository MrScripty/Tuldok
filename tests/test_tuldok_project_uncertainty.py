"""Independent unit arithmetic and comparisons on original local benchmark products."""
from importlib import metadata
import json
import math
from pathlib import Path
import random
import runpy
import sys
import statistics
import unittest
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase, REPOSITORY
from test_tuldok_project_cli import run
from tuldok_project import study_runs, uncertainty, v1
from tuldok_project.errors import ProjectError


def _decode(path):
    return json.loads(path.read_text())


class Managed(BuildCase):
    def test_wave_seeds(self):
        try:
            version = metadata.version('torch')
        except metadata.PackageNotFoundError:
            self.skipTest('Requires CPU-only PyTorch.')
        if not version.endswith('+cpu'):
            self.skipTest('Use a CPU-only PyTorch build.')
        from tuldok_project import environments, store
        example = runpy.run_path(str(REPOSITORY / 'examples/paired-waves/study.py'))
        destination = self.root / 'paired'
        manifest = example['prepare'](destination)
        self.addCleanup(store.drop_project, manifest['id'])
        self.folder = destination / 'project'
        with self.assertRaises(FileExistsError):
            example['prepare'](destination)
        self.commit('Pair two learning rates on four CPU wave seeds')
        with self.opened() as project:
            connection = environments.connect(project, 'environments/cpu', sys.executable)
            self.assertTrue(connection['ok'], connection)
        with self.assertRaisesRegex(SystemExit, 'outstanding work'):
            example['report'](destination)
        done = self.build('benchmarks/held-out')
        self.assertTrue(done['ok'], done)
        seeds = [3, 7, 11, 19]
        runs = {item['subject']: item for item in self.products('benchmarks/held-out')}
        pairs = [[runs[f'wave-{side}-{seed}']['run_id'] for side in (0, 1)] for seed in seeds]
        report = example['report'](destination)
        args = ['uncertainty', self.folder, 'error', '--unit', 'fit', '--json', '--require-interval']
        for pair in pairs:
            args.extend(['--pair', *pair])
        cli = run(*args)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), report)
        self.assertEqual((report['status'], report['units']), ('estimated', 4), report)
        self.assertEqual(len({pair[side]['fit']['run'] for pair in report['pairs']
                              for side in ('baseline', 'candidate')}), 8)
        self.assertEqual([pair['candidate']['fit']['seed'] for pair in report['pairs']], seeds)
        self.assertEqual([pair['paired'] for pair in report['pairs']], [400] * 4)
        paired = v1.uncertainty(self.folder, 'error', pairs, unit='fit', interval_method='paired-t')
        self.assertEqual(example['report'](destination, interval_method='paired-t'), paired)
        cli = run(*args, '--interval-method', 'paired-t')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), paired)
        self.assertEqual(paired['estimate'], report['estimate'])
        self.assertEqual(paired['pairs'], report['pairs'])
        self.assertEqual(paired['interval']['degrees_of_freedom'], 3)
        self.assertIn('normally distributed', ' '.join(paired['warnings']))
        unavailable = run('uncertainty', self.folder, 'error', '--unit', 'fit', '--json', '--require-interval',
                          '--pair', *pairs[0], '--interval-method', 'paired-t')
        self.assertEqual(unavailable.returncode, 3, unavailable.stderr)
        self.assertIsNone(json.loads(unavailable.stdout)['interval'])
        crossed = example['report'](destination, unit='fit-case')
        args[4] = 'fit-case'
        both = run(*args)
        self.assertEqual(both.returncode, 0, both.stderr)
        self.assertEqual(json.loads(both.stdout), crossed)
        self.assertEqual(crossed['axes'], dict(fits=4, panel_unit='case', panel_units=400))
        self.assertEqual(crossed['estimate'], report['estimate'])
        self.assertEqual(crossed['pairs'], report['pairs'])
        self.assertNotEqual(crossed['interval']['low'], report['interval']['low'])
        args.remove('--json')
        self.assertIn('4 fit pairs × 400 cases', run(*args).stdout)
        means = {}
        for name, item in runs.items():
            rows = _decode(Path(item['directory']) / 'results.json')['values']
            means[name] = statistics.mean(row['value'] for row in rows if row['metric'] == 'error')
        differences = [means[f'wave-1-{seed}'] - means[f'wave-0-{seed}'] for seed in seeds]
        self.assertAlmostEqual(paired['interval']['standard_error'], statistics.stdev(differences) / 2, delta=1e-12)
        self.assertAlmostEqual(report['estimate']['difference'], statistics.mean(differences), delta=1e-12)
        cases = v1.uncertainty(self.folder, 'error', pairs[:1], unit='case')
        self.assertEqual(cases['units'], 400)
        self.assertAlmostEqual(cases['estimate']['difference'], differences[0], delta=1e-12)
        self.assertEqual(self.plan('benchmarks/held-out')['counts']['build'], 0)
        print('CPU wave study', json.dumps(dict(differences=differences, means=report['estimate'],
                                                fit_interval=report['interval'], case_interval=cases['interval'])))

    def test_cli_historical_evidence_and_evaluator_only_rebuild(self):
        self.assertTrue(self.build('benchmarks/score')['ok'])

        def subjects():
            return {r['subject']: r['run_id'] for r in self.products('benchmarks/score')}

        before = subjects()
        left, right = before['zero'], before['fit-a']
        args = ['uncertainty', self.folder, 'error', '--pair', left[:12], right[:12]]
        result = v1.uncertainty(self.folder, 'error', [(left, right)], unit='case')
        self.assertEqual(v1.capabilities()['uncertainty']['format'], result['format'])
        self.assertEqual((result['units'], result['status']), (6, 'estimated'))
        self.assertIsNone(result['pairs'][0]['baseline']['fit'])
        self.assertEqual(result['pairs'][0]['candidate']['fit']['run'], self.products('recipes/fit-a')[0]['run_id'])
        shown = run(*args, '--unit', 'case', '--require-interval')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('Candidate minus baseline', shown.stdout)
        refused = run(*args, '--unit', 'fit', '--require-interval', '--json')
        self.assertEqual(refused.returncode, 3, refused.stderr)
        self.assertIsNone(json.loads(refused.stdout)['interval'])
        self.write_code('score.py', (self.code / 'score.py').read_text() + '\n# new evaluation revision\n')
        self.commit('Edit only evaluator')
        done = self.build('benchmarks/score')
        self.assertEqual([r['reference'] for r in done['steps']], ['benchmarks/score'] * 2)
        after = subjects()
        self.assertNotEqual(before, after)
        mixed = [(left, after['fit-a'])]
        with self.assertRaisesRegex(ProjectError, 'one benchmark revision'):
            v1.uncertainty(self.folder, 'error', mixed, unit='case')
        old = run(*args, '--unit', 'case', '--json')
        self.assertEqual(old.returncode, 0, old.stderr)
        self.assertEqual(json.loads(old.stdout), result)
        with self.opened() as project:
            from tuldok_project import builds
            path = Path(builds.inspection_product(project, right)['directory']) / 'values.json'
        path.chmod(0o644)
        path.write_bytes(path.read_bytes().replace(b'case-0', b'case-z'))
        damaged = run(*args, '--unit', 'case', '--json')
        self.assertEqual(damaged.returncode, 1, damaged.stderr)
        self.assertIn('Cannot verify run', damaged.stderr)
        self.assertFalse(damaged.stdout)

    def test_managed_session_and_source_groups_and_shared_training(self):
        def groups(doc):
            doc['summary'] = {'group_by': ['lab', 'session', 'pass']}
            doc['subjects'][1].update(recipe='recipes/fit-a', argument='{recipe}/weights.json')

        self.edit('benchmarks/score', groups)
        score = (self.code / 'score.py').read_text()
        self.write_code('score.py', score.replace("metric = 'unknown-metric'", """
for index, row in enumerate(values):
    k = index // 2
    row['group'] = dict(lab='a' if k < 4 else 'b', session='s' + str(k // 2), **{'pass': k % 2})
metric = 'unknown-metric'"""))
        self.commit('Two subjects refer to the same fit')
        done = self.build('benchmarks/score')
        self.assertTrue(done['ok'], done)
        pair = [r['run_id'] for r in self.products('benchmarks/score')]
        source = v1.uncertainty(self.folder, 'error', [pair], unit='source', group_by=['lab', 'session'])
        self.assertEqual(source['units'], 2)
        self.assertEqual(source['shared_training_runs'], [self.products('recipes/fit-a')[0]['run_id']])
        self.assertEqual(source['estimate']['difference'], 0)
        args = ['uncertainty', self.folder, 'seconds', '--pair', *pair, '--unit', 'session', '--group-by', 'session']
        times = run(*args, '--json')
        self.assertEqual(times.returncode, 0, times.stderr)
        self.assertEqual(json.loads(times.stdout)['units'], 3)
        self.assertTrue(source['warnings'])
        with self.assertRaises(ProjectError):
            v1.uncertainty(self.folder, 'error', [(pair[0], pair[0])], unit='case')
        with self.assertRaises(ProjectError):
            v1.uncertainty(self.folder, 'error', [pair], unit='session', group_by=['clock'])
        with self.assertRaises(ProjectError):
            v1.uncertainty(self.folder, 'oops', [pair], unit='case')

    def test_two_readouts_per_fit_give_one_vote_per_seed(self):
        self.write_code('train.py', (self.code / 'train.py').read_text() + """
with open(os.path.join(arguments.out, 'second.json'), 'w') as handle:
    json.dump({'constant': settings['seed'] + 10}, handle)
""")
        subjects = []
        for name, seed in [('fit-a', 3), ('fit-b', 7)]:
            doc = _decode(self.folder / 'recipes/fit-b.json')
            doc['run']['settings']['seed'] = seed
            doc['run']['outputs']['second'] = dict(path='second.json', role='weights')
            (self.folder / f'recipes/{name}.json').write_text(json.dumps(doc))
            for head in ('weights', 'second'):
                subjects.append(dict(name=f'{name}-{head}', recipe='recipes/'+name, argument='{recipe}/'+head+'.json'))
        path = self.folder / 'benchmarks/score.json'
        path.write_text(json.dumps(dict(_decode(path), subjects=subjects)))
        self.commit('Compare two readouts of each fit.')
        self.assertTrue(self.build('benchmarks/score')['ok'])
        runs = {p['subject']: p['run_id'] for p in self.products('benchmarks/score')}
        pairs = [[runs[f'{name}-{head}'] for head in ('weights', 'second')] for name in ('fit-a', 'fit-b')]
        default = v1.uncertainty(self.folder, 'error', pairs, unit='fit')
        self.assertEqual(default['status'], 'descriptive')
        report = v1.uncertainty(self.folder, 'error', pairs, unit='within-fit', interval_method='paired-t')
        self.assertEqual(report['status'], 'estimated', report['issues'])
        self.assertEqual(report['units'], 2)
        self.assertEqual(report['shared_training_runs'], default['shared_training_runs'])
        self.assertEqual(len(report['shared_training_runs']), 2)
        self.assertEqual(report['interval']['degrees_of_freedom'], 1)
        self.assertAlmostEqual(report['interval']['standard_error'], 2.)
        args = ['uncertainty', self.folder, 'error', '--unit', 'within-fit', '--interval-method', 'paired-t',
                '--pair', *pairs[0], '--pair', *pairs[1], '--require-interval']
        shown = run(*args, '--json')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertEqual(json.loads(shown.stdout), report)
        self.assertIn('one vote', run(*args).stdout)
        wrong = v1.uncertainty(self.folder, 'error', [pairs[0], pairs[1][::-1]], unit='within-fit')
        self.assertIsNone(wrong['interval'])

    def test_repeated_panel_does_not_supply_independent_sources(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['batch']}))
        score = (self.code / 'score.py').read_text()
        self.write_code('score.py', score.replace("metric = 'unknown-metric'", """
values = [dict(row, group={'batch': batch}) for batch in ('a', 'b') for row in values]
metric = 'unknown-metric'"""))
        self.commit('Repeat the same six cases in two batches')
        self.assertTrue(self.build('benchmarks/score')['ok'])
        pair = [r['run_id'] for r in self.products('benchmarks/score')]
        report = v1.uncertainty(self.folder, 'error', [pair], unit='source', group_by=['batch'])
        self.assertEqual(report['status'], 'incomplete', report['interval'])
        self.assertIsNone(report['estimate'])
        self.assertIsNone(report['interval'])
        self.assertEqual(report['pairs'][0]['paired'], 12)
        self.assertEqual(report['pairs'][0]['cases'], 6)
        self.assertIn('source path', ' '.join(report['issues']))
        args = ['uncertainty', self.folder, 'error', '--pair', *pair, '--unit', 'source',
                '--group-by', 'batch', '--require-interval']
        result = run(*args, '--json')
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        text = run(*args)
        self.assertEqual(text.returncode, 3, text.stderr)
        self.assertIn('case-0', text.stdout)
        self.assertIn('Interval unavailable', text.stdout)
        self.assertEqual(v1.uncertainty(self.folder, 'error', [pair], unit='case')['units'], 6)
        sessions = v1.uncertainty(self.folder, 'seconds', [pair], unit='session', group_by=['batch'])
        self.assertEqual((sessions['status'], sessions['units']), ('estimated', 2))

    def test_incomplete_values_remain_visible_and_mixed_execution_is_refused(self):
        score = (self.code / 'score.py').read_text()
        self.write_code('score.py', score.replace("metric = 'unknown-metric'", """
if arguments.name == 'zero':
    values[0].update(value=None, reason='solver failed')
    del values[2]
metric = 'unknown-metric'"""))
        self.commit('Retain missing measurements')
        self.assertTrue(self.build('benchmarks/score')['ok'])
        runs = {item['subject']: item['run_id'] for item in self.products('benchmarks/score')}
        pair = [runs['zero'], runs['fit-a']]
        result = run('uncertainty', self.folder, 'error', '--pair', *pair, '--unit', 'case',
                     '--require-interval', '--json')
        self.assertEqual(result.returncode, 3, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['status'], 'incomplete')
        self.assertIsNone(report['interval'])
        self.assertEqual([row['baseline'] for row in report['pairs'][0]['missing_examples']],
                         ['solver failed', 'absent'])
        with patch.object(study_runs, 'MAX_BYTES', 1), self.assertRaises(ProjectError):
            v1.uncertainty(self.folder, 'error', [pair], unit='case')
        with patch.object(study_runs, 'MAX_ROWS', 1), self.assertRaises(ProjectError):
            v1.uncertainty(self.folder, 'error', [pair], unit='case')
        with self.opened() as project:
            project._execute("UPDATE {schema}.runs SET env = env || jsonb_build_object('CONTROL', 'changed') "
                             "WHERE id = %s", (pair[1],))
        with self.assertRaisesRegex(ProjectError, 'environment'):
            v1.uncertainty(self.folder, 'error', [pair], unit='case')

    def test_scratch_results_and_nonbenchmark_producers_do_not_establish_fit_history(self):
        self.assertTrue(self.build('benchmarks/score', scratch=True)['ok'])
        pair = [item['run_id'] for item in self.products('benchmarks/score')]
        with self.assertRaisesRegex(ProjectError, 'committed benchmark'):
            v1.uncertainty(self.folder, 'error', [pair], unit='case')
        pair[0] = self.products('recipes/fit-a')[0]['run_id']
        with self.assertRaisesRegex(ProjectError, 'committed benchmark'):
            v1.uncertainty(self.folder, 'error', [pair], unit='case')


def _panel(name, rows, seed=42):
    fit = dict(run=name, seed=seed, design_sha256=name[0], continued=False)
    return study_runs.Panel(dict(run='benchmark-' + name, fit=fit, training_runs=[name]), rows)


def _pair(index, effects, seed=None):
    seed = index if seed is None else seed
    left = {(f'c{i}', ()): (float(i), None) for i in range(len(effects))}
    right = {(f'c{i}', ()): (float(i) + value, None) for i, value in enumerate(effects)}
    return _panel('a' + str(index), left, seed), _panel('b' + str(index), right, seed)


def _study(pairs, **cases):
    return study_runs.Study(dict(cases=cases), pairs)


class Replication(unittest.TestCase):
    def test_secondary_observations_must_keep_each_cases_declared_source(self):
        def panel(site):
            return _panel('a', {('c', (('site', site),)): (1, None)})

        study = _study([(panel('north'), panel('north'))])
        study.secondary = _study([(panel('north'), panel('south'))])
        with self.assertRaisesRegex(ProjectError, 'declared groups'):
            uncertainty.secondary_panel(study, ['site'])

    def test_omit_fit_uses_complete_panel_and_preserves_default(self):
        pairs = [_pair(i, [value] * 3, seed) for i, (seed, value) in enumerate([(97, -3), (71, 1), (83, 3)])]
        for unit in ('fit', 'fit-case'):
            study = _study(pairs)
            report = uncertainty.analyse(study, unit=unit, limit=1, omit_one_fit=True)
            result = report.pop('fit_sensitivity')['difference']
            self.assertEqual(report, uncertainty.analyse(study, unit=unit, limit=1))
            self.assertEqual(result, v1.fit_sensitivity([(97, -3), (71, 1), (83, 3)]))
            self.assertEqual([row['effect'] for row in result['omissions']], ['unchanged', 'tie', 'reversal'])
            self.assertEqual([row['remaining_mean'] for row in result['omissions']], [2, 0, -1])

    def test_custom_fit_omissions_keep_seeds_and_avoid_cancellation(self):
        rows = [(83, 1e200), (71, -2.5), (97, 1)]
        result = v1.fit_sensitivity(rows)
        self.assertEqual(result['omissions'][0], dict(seed=83, difference=1e200, remaining_mean=-.75, effect='reversal'))
        self.assertEqual(result['omissions'][::-1], v1.fit_sensitivity(rows[::-1])['omissions'])
        ties = v1.fit_sensitivity([(7, -1), (9, 1)])
        self.assertEqual([row['effect'] for row in ties['omissions']], ['break_tie'] * 2)
        invalid = [None, {1: 2}, [(1, 2)], [None, None], [(1, 2)] * 2, list(enumerate(range(65)))]
        for pair in [0, (1,), (True, 2), (1, True), (1, math.nan), (1, math.inf), (1, 10**400)]:
            invalid.append([pair, (3, 1)])
        for bad in invalid:
            with self.subTest(bad=bad), self.assertRaises(ProjectError):
                v1.fit_sensitivity(bad)

    def test_omissions_withheld_for_invalid_fit_panels(self):
        shared = [_pair(1, [1]), _pair(2, [2])]
        shared[1][0].evidence['training_runs'].append('a1')
        for pairs in (shared, [_pair(1, [1])], [_pair(1, [1]), _pair(2, [2], 1)],
                      [_pair(1, [1]), _pair(2, [2, 3])]):
            result = uncertainty.analyse(_study(pairs), unit='fit', omit_one_fit=True)
            self.assertTrue(result['issues'])
            self.assertIsNone(result['fit_sensitivity'])
        for extra in [dict(unit='source', group_by=['site']), dict(unit='case'), dict(unit='fit', comparisons={}),
                      dict(unit='fit', components=['a', 'b']), dict(unit='within-fit', tradeoff='score')]:
            with self.assertRaisesRegex(ProjectError, 'omit_one_fit'):
                v1.uncertainty(None, omit_one_fit=True, **extra)

    def test_paired_t_uses_every_seed_once_even_when_examples_are_truncated(self):
        effects = [-2, 0, 2, 4]
        study = _study([_pair(i, [d] * 400) for i, d in enumerate(effects)])
        result = uncertainty.analyse(study, unit='fit', interval_method='paired-t', limit=1)
        self.assertEqual(result['units'], 4)
        self.assertTrue(result['truncated'])
        self.assertEqual(result['estimate']['difference'], 1)
        interval = result['interval']
        self.assertEqual((interval['method'], interval['degrees_of_freedom']), ('paired_t', 3))
        self.assertAlmostEqual(interval['standard_error'], math.sqrt(5 / 3))
        margin = 3.182446305284263 * math.sqrt(5 / 3)
        self.assertAlmostEqual(interval['low'], 1 - margin, delta=1e-10)
        self.assertAlmostEqual(interval['high'], 1 + margin, delta=1e-10)
        self.assertEqual(uncertainty.analyse(study, unit='fit'),
                         uncertainty.analyse(study, unit='fit', interval_method='bootstrap'))

    def test_paired_t_requires_valid_design_and_estimable_spread(self):
        def analyse(pairs):
            return uncertainty.analyse(_study(pairs), unit='fit', interval_method='paired-t')

        for pairs in [[_pair(0, [1])], [_pair(0, [2]), _pair(1, [2])],
                      [_pair(0, [2]), _pair(1, [4], seed=0)], [_pair(0, [2]), _pair(1, [2, 3])]]:
            result = analyse(pairs)
            self.assertIsNone(result['interval'])
            self.assertTrue(result['issues'])
            self.assertEqual(result['interval_method'], 'paired-t')
        for unit in ('case', 'source', 'session', 'fit-case', 'fit-source'):
            with self.subTest(unit=unit), self.assertRaisesRegex(ProjectError, 'paired-t'):
                uncertainty.analyse(_study([]), unit=unit, interval_method='paired-t')
        for method in ['unknown', None, [], True]:
            with self.assertRaises(ProjectError):
                uncertainty.analyse(_study([]), unit='fit', interval_method=method)
        for scale in (1e-200, 1e200):
            result = analyse([_pair(0, [-scale]), _pair(1, [scale])])
            self.assertAlmostEqual(result['interval']['high'] / scale, 1 / math.tan(math.pi / 40), places=12)

    def test_paired_t_keeps_nested_weights_and_missing_case_checks(self):
        pairs = []
        for i, change in enumerate([4, 8]):
            left = {('a', (('site', 'one'),)): (0, None), ('b', (('site', 'one'),)): (0, None),
                    ('c', (('site', 'two'),)): (0, None)}
            right = dict(left)
            right['c', (('site', 'two'),)] = (change, None)
            pairs.append((_panel(f'a{i}', left, i), _panel(f'b{i}', right, i)))
        options = dict(unit='fit', group_by=['site'], interval_method='paired-t')
        result = uncertainty.analyse(_study(pairs), **options)
        self.assertEqual(result['estimate']['difference'], 3)
        self.assertAlmostEqual(result['interval']['standard_error'], 1)
        pairs[1][0].rows['a', (('site', 'one'),)] = (None, 'diverged')
        result = uncertainty.analyse(_study(pairs), **options)
        self.assertEqual(result['status'], 'incomplete')
        self.assertIsNone(result['estimate'])
        self.assertIsNone(result['interval'])

    def test_crossed_draws_match_flat_intersections_and_keep_column_identity(self):
        # Include a seed-by-case interaction. The two sides have different offsets for each case.
        effects = [[(i - 5) * (j - 2) + 3 * j for j in range(11)] for i in range(12)]
        pairs = [_pair(i, row) for i, row in enumerate(effects)]
        result = uncertainty.analyse(_study(pairs), unit='fit-case')
        self.assertEqual(result['axes'], dict(fits=12, panel_unit='case', panel_units=11))
        self.assertEqual(result['interval']['method'], 'paired_crossed_percentile')
        self.assertNotIn('Few', ' '.join(result['warnings']))
        self.assertIn('too wide', ' '.join(result['warnings']))
        rng = random.Random(20261119)
        draws = []
        for _ in range(2000):
            fits = rng.choices(range(12), k=12)
            cases = rng.choices(sorted(range(11), key=lambda j: f'c{j}'), k=11)
            baseline = statistics.mean(cases)
            candidate = statistics.mean(j + effects[i][j] for i in fits for j in cases)
            draws.append(candidate - baseline)
        expected = statistics.quantiles(draws, n=40, method='inclusive')
        self.assertAlmostEqual(result['interval']['low'], expected[0], delta=1e-12)
        self.assertAlmostEqual(result['interval']['high'], expected[-1], delta=1e-12)
        for left, right in pairs:
            right.rows = dict(reversed(right.rows.items()))
        reordered = uncertainty.analyse(_study(pairs[::-1]), unit='fit-case', limit=1)
        self.assertEqual(reordered['interval'], result['interval'])
        self.assertEqual(reordered['examples'][0]['baseline_seed'], 11)
        flipped = uncertainty.analyse(_study([(right, left) for left, right in pairs]), unit='fit-case')
        self.assertAlmostEqual(flipped['interval']['high'], -expected[0], delta=1e-12)

    def test_equal_fit_means_can_hide_panel_variation(self):
        pairs = [_pair(i, [-10, 10]) for i in range(10)]
        fixed = uncertainty.analyse(_study(pairs), unit='fit')
        self.assertEqual((fixed['interval']['low'], fixed['interval']['high']), (0, 0))
        both = uncertainty.analyse(_study(pairs), unit='fit-case')
        self.assertEqual((both['interval']['low'], both['interval']['high']), (-10, 10))
        self.assertIn('Few', ' '.join(both['warnings']))
        self.assertNotIn('zero-width', ' '.join(both['warnings']))

    def test_crossed_sources_keep_whole_families_and_refuse_split_cases(self):
        def grouped(seed):
            left, right = {}, {}
            for f, e, case, repeats, delta in [('a', 'x', 'p', 70, 2), ('a', 'x', 'q', 1, 6),
                                               ('a', 'y', 'r', 1, 8), ('b', 'x', 's', 1, 20)]:
                for i in range(repeats):
                    key = (case, (('episode', e), ('family', f), ('tick', str(i))))
                    left[key], right[key] = (i, None), (i + delta + seed, None)
            return _panel(f'a{seed}', left, seed), _panel(f'b{seed}', right, seed)
        pairs = [grouped(i) for i in range(3)]
        options = dict(unit='fit-source', group_by=['family', 'episode'])
        result = uncertainty.analyse(_study(pairs, count=4), **options)
        self.assertEqual(result['axes'], dict(fits=3, panel_unit='source', panel_units=2))
        self.assertEqual(result['estimate']['difference'], 14)
        equivalent = uncertainty.analyse(_study([_pair(i, [6 + i, 20 + i]) for i in range(3)]), unit='fit-case')
        self.assertEqual(result['interval'], equivalent['interval'])
        for pair in pairs:
            for panel in pair:
                panel.rows['p', (('episode', 'x'), ('family', 'b'))] = (0, None)
        split = uncertainty.analyse(_study(pairs, count=4), **options)
        self.assertEqual(split['status'], 'incomplete')
        self.assertIsNone(split['estimate'])
        self.assertIsNone(split['interval'])
        self.assertIn('source path', ' '.join(split['issues']))

    def test_crossed_inference_requires_both_axes_and_complete_matched_observations(self):
        for pairs in ([_pair(0, [1, 2])], [_pair(i, [i]) for i in range(10)]):
            result = uncertainty.analyse(_study(pairs), unit='fit-case')
            self.assertEqual(result['status'], 'descriptive')
            self.assertIsNone(result['interval'])
        for change in ('null', 'absent', 'both absent', 'substitute'):
            pairs = [_pair(i, [1, 2, 3]) for i in range(3)]
            for panel in pairs[1] if change in ('both absent', 'substitute') else pairs[1][:1]:
                row = panel.rows.pop(('c0', ()))
                if change == 'null':
                    panel.rows['c0', ()] = (None, 'failed')
                if change == 'substitute':
                    panel.rows['other', ()] = row
            report = uncertainty.analyse(_study(pairs), unit='fit-case')
            self.assertEqual(report['status'], 'incomplete')
            self.assertIsNone(report['estimate'])
            self.assertIsNone(report['interval'])
            self.assertEqual(report['axes']['fits'], 0)
        with patch.object(uncertainty, 'MAX_UNITS', 2), self.assertRaises(ProjectError):
            uncertainty.analyse(_study([_pair(i, [1, 2, 3]) for i in range(2)]), unit='fit-case')

    def test_fit_block_draws_match_an_independent_paired_oracle(self):
        effects = [-7, -4, -1, -1, 0, 0, 0, 1, 2, 4, 9, 20]
        pairs = [_pair(i, [d - 1, d, d + 1]) for i, d in enumerate(effects)]
        result = uncertainty.analyse(_study(pairs), unit='fit')
        self.assertEqual(result['units'], len(pairs))
        self.assertEqual(result['estimate']['difference'], statistics.mean(effects))
        rng = random.Random(20261119)
        draws = []
        for _ in range(2000):
            positions = rng.choices(range(len(effects)), k=len(effects))
            left = statistics.mean(1 for i in positions)
            right = statistics.mean(1 + effects[i] for i in positions)
            draws.append(right - left)
        expected = statistics.quantiles(draws, n=40, method='inclusive')
        self.assertAlmostEqual(result['interval']['low'], expected[0], places=12)
        self.assertAlmostEqual(result['interval']['high'], expected[-1], places=12)
        repeated = [_pair(i, [d - 1, d, d + 1] * 100) for i, d in enumerate(effects)]
        more = uncertainty.analyse(_study(repeated[::-1]), unit='fit', limit=2)
        self.assertEqual(more['interval'], result['interval'])
        self.assertTrue(more['truncated'])
        self.assertEqual(len(more['examples']), 2)

    def test_only_declared_source_levels_must_be_unique_for_a_case(self):
        keys = [('c1', (('family', 'A'), ('episode', 'x'))),
                ('c1', (('family', 'A'), ('episode', 'y'))),
                ('c2', (('family', 'B'), ('episode', 'x')))]
        left = {key: (0, None) for key in keys}
        right = {key: (value, None) for key, value in zip(keys, [2, 4, 9], strict=True)}
        data = _study([(_panel('a', left), _panel('b', right))], count=2)
        family = uncertainty.analyse(data, unit='source', group_by=['family'])
        self.assertEqual(family['estimate']['difference'], 6)
        nested = uncertainty.analyse(data, unit='source', group_by=['family', 'episode'])
        self.assertEqual(nested['status'], 'incomplete')
        self.assertIn('c1', ' '.join(nested['issues']))
        self.assertIsNone(nested['interval'])
        del left[keys[1]]
        missing = uncertainty.analyse(data, unit='source', group_by=['family', 'episode'])
        self.assertEqual(missing['pairs'][0]['missing_examples'][0]['baseline'], 'absent')
        self.assertIn('c1', ' '.join(missing['issues']))
        self.assertIsNone(missing['estimate'])

    def test_nested_sources_equal_weight_at_every_level(self):
        left, right = {}, {}
        # Family A has one trajectory with 100 repeated readings of one case,
        # then another case, plus a second trajectory. B has just one measurement.
        for family, episode, case, copies, value in [('A', 'x', 'c1', 100, 2), ('A', 'x', 'c2', 1, 6),
                                                     ('A', 'y', 'c3', 1, 8), ('B', 'z', 'c4', 1, 20)]:
            for i in range(copies):
                key = (case, (('episode', episode), ('family', family), ('tick', str(i))))
                left[key], right[key] = (0, None), (value, None)
        data = _study([(_panel('a', left), _panel('b', right))], count=4)
        nested = uncertainty.analyse(data, unit='source', group_by=['family', 'episode'])
        self.assertEqual(nested['units'], 2)
        self.assertEqual(nested['estimate']['difference'], 13)
        self.assertEqual([e['difference'] for e in nested['examples']], [6, 20])
        self.assertEqual((nested['interval']['low'], nested['interval']['high']), (6, 20))
        cases = uncertainty.analyse(data, unit='case')
        self.assertEqual(cases['units'], 4)
        self.assertEqual(cases['estimate']['difference'], 9)
        sessions = uncertainty.analyse(data, unit='session', group_by=['episode'])
        self.assertEqual(sessions['units'], 3)
        self.assertAlmostEqual(sessions['estimate']['difference'], 32 / 3)

    def test_missing_observations_withhold_inference_and_preserve_reasons(self):
        left, right = _pair(1, [1, 2, 3, 4])
        del left.rows['c0', ()]
        right.rows['c1', ()] = (None, 'diverged')
        result = uncertainty.analyse(_study([(left, right)]), unit='case')
        self.assertEqual(result['status'], 'incomplete')
        self.assertIsNone(result['estimate'])
        self.assertIsNone(result['interval'])
        report = result['pairs'][0]
        self.assertEqual((report['paired'], report['missing']), (2, 2))
        self.assertEqual(report['missing_examples'][0]['baseline'], 'absent')
        self.assertEqual(report['missing_examples'][1]['candidate'], 'diverged')
        self.assertTrue(uncertainty.analyse(_study([(left, right)]), unit='case', limit=1)
                        ['pairs'][0]['missing_truncated'])
        for study, unit in [(_study([_pair(0, [1, 2])], count=3), 'case'),
                            (_study([_pair(0, [1, 2]), _pair(1, [2, 3, 4])]), 'fit')]:
            self.assertEqual(uncertainty.analyse(study, unit=unit)['status'], 'incomplete')

    def test_one_session_with_many_repetitions_never_supplies_an_interval(self):
        left = {('batch', (('pass', str(index)), ('session', 'only'))): (float(index), None)
                for index in range(400)}
        right = {key: (value + 10, None) for key, (value, _) in left.items()}
        study = _study([(_panel('a', left), _panel('b', right))])
        report = uncertainty.analyse(study, unit='session', group_by=['session'])
        self.assertEqual(report['units'], 1)
        self.assertEqual(report['pairs'][0]['paired'], 400)
        self.assertEqual(report['estimate']['difference'], 10)
        self.assertIsNone(report['interval'])

    def test_recovery_requires_ancestors_and_keeps_shared_attempts_descriptive(self):
        a, b = _pair(0, [1, 2])
        c, d = _pair(1, [2, 4])
        study = _study([(a, b), (c, d)])
        fit = a.evidence['fit']
        fit.update(continued=True, attempts=['parent', fit['run']])
        self.assertEqual(uncertainty.analyse(study, unit='fit')['status'], 'descriptive')
        a.evidence['training_runs'].append('parent')
        self.assertEqual(uncertainty.analyse(study, unit='fit')['status'], 'estimated')
        d.evidence['training_runs'].append('parent')
        result = uncertainty.analyse(study, unit='fit')
        self.assertEqual(result['shared_training_runs'], ['parent'])
        self.assertEqual(result['status'], 'descriptive')
        self.assertIsNone(result['interval'])

    def test_within_fit_sharing_stops_at_the_pair_boundary(self):
        def pairs():
            data = [_pair(i, [i, 2*i]) for i in range(3)]
            for a, b in data:
                b.evidence['fit']['run'] = a.evidence['fit']['run']
                b.evidence['training_runs'] = list(a.evidence['training_runs'])
            return data

        def analyse(data):
            return uncertainty.analyse(_study(data), unit='within-fit', omit_one_fit=True)

        valid = analyse(pairs())
        self.assertEqual(valid['fit_sensitivity']['difference'],
                         v1.fit_sensitivity([(0, 0), (1, 1.5), (2, 3)]))
        self.assertEqual(valid['estimate']['difference'], 1.5)
        self.assertEqual(valid['interval']['method'], 'paired_unit_percentile')
        self.assertEqual(valid['units'], 3)
        self.assertIsNone(analyse([_pair(i, [i]) for i in range(3)])['interval'])
        for change in ('ancestor', 'repeated seed', 'argument', 'continued', 'missing'):
            data = pairs()
            for pair in data:
                for panel in pair:
                    fit = panel.evidence['fit']
                    if change == 'ancestor':
                        panel.evidence['training_runs'].append('common')
                    elif change == 'repeated seed':
                        fit['seed'] = 1
                    elif change == 'argument':
                        fit['design_sha256'] = 'same'
                    elif change == 'continued':
                        fit['continued'] = True
            if change == 'missing':
                data[-1][0].rows.popitem()
            with self.subTest(change=change):
                self.assertIsNone(analyse(data)['interval'])

    def test_seeds_ancestors_and_controlled_fit_settings(self):
        for code in ('seed', 'mismatch', 'design', 'ancestor', 'continued', 'unrecorded'):
            with self.subTest(code=code):
                a, b = _pair(0, [1, 2])
                c, d = _pair(1, [2, 4])
                if code == 'seed':
                    c.evidence['fit']['seed'] = d.evidence['fit']['seed'] = 0
                if code == 'mismatch':
                    d.evidence['fit']['seed'] = 72
                if code == 'design':
                    c.evidence['fit']['design_sha256'] = 'drift'
                if code == 'ancestor':
                    a.evidence['training_runs'].append('shared')
                    d.evidence['training_runs'].append('shared')
                if code == 'continued':
                    c.evidence['fit']['continued'] = True
                if code == 'unrecorded':
                    b.evidence['fit'] = None
                for unit in ('fit', 'fit-case'):
                    result = uncertainty.analyse(_study([(a, b), (c, d)]), unit=unit)
                    self.assertEqual(result['status'], 'descriptive')
                    self.assertTrue(result['issues'])
                    self.assertIsNone(result['interval'])
                    self.assertEqual(result['estimate']['difference'], 2.25)
        one = uncertainty.analyse(_study([_pair(1, [1] * 400)]), unit='fit')
        self.assertEqual(one['units'], 1)
        self.assertIsNone(one['interval'])

    def test_invalid_options_and_overflow(self):
        data = _study([_pair(1, [1, 2])])
        for options in [dict(unit='foo'), dict(unit='session'), dict(unit='case', group_by=['one']),
                        dict(unit='fit', limit=False), dict(unit='source', group_by=['a', 'a']),
                        dict(unit='source', group_by=['unobserved']), dict(unit='fit-source'),
                        dict(unit='fit-case', group_by=['one'])]:
            with self.subTest(options=options), self.assertRaises(ProjectError):
                uncertainty.analyse(data, **options)
        with self.assertRaises(ProjectError):
            uncertainty.analyse(_study(data.pairs * 2), unit='case')
        for value in (1e308, math.inf):
            left, right = _pair(1, [0, 1])
            left.rows['c0', ()], right.rows['c0', ()] = (-value, None), (value, None)
            with self.assertRaises(ProjectError):
                uncertainty.analyse(_study([(left, right)]), unit='case')
