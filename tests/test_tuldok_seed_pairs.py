"""Current products can be matched without guessing a seed from the name."""
import json
from pathlib import Path

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import v1
from tuldok_project.errors import ProjectError


class SeedFixture:
    def prepare(self, right=(3, 17), shared=False, held=None):
        subjects = []
        for name, seed in zip(('base-a', 'base-b', 'try-a', 'try-b'), (17, 3, *right), strict=True):
            template = json.loads((self.folder/'recipes/fit-a.json').read_text())
            if name == held:
                template['earlier_work'] = dict(rebuild='needs-work', reason='Awaiting review.')
            command = template['run']
            del command['settings_file']
            command['settings'] = dict(steps=4, scale=2 if name.startswith('base') else 3)
            if seed is not None:
                command['settings']['seed'] = seed
            (self.folder/'recipes'/f'{name}.json').write_text(json.dumps(template))
            recipe = ('base-a' if seed == 17 else 'base-b') if shared else name
            subjects.append(dict(name=name, recipe='recipes/'+recipe, argument='{recipe}/weights.json'))
        self.edit('benchmarks/score', lambda doc: doc.update(subjects=subjects))
        self.commit('Use opposite subject ordering for the same integer seeds.')
        self.build_all()
        return {row['subject']: row for row in self.products('benchmarks/score')}


class RecordedSeeds(SeedFixture, BuildCase):
    def compare(self, left='base-', right='try-'):
        return v1.uncertainty(self.folder, 'error', v1.pair_seeds('score', left, right), unit='fit')

    def test_opposite_names_reproduce_explicit_pairs_without_running_anything(self):
        products = self.prepare()
        runs = self.runs()
        pairs = [[products[k]['run_id'] for k in names]
                 for names in [('base-b', 'try-a'), ('base-a', 'try-b')]]
        explicit = v1.uncertainty(self.folder, 'error', pairs, unit='fit')
        self.assertEqual(self.compare(), explicit)
        self.assertEqual([row['baseline']['fit']['seed'] for row in explicit['pairs']], [3, 17])
        args = ('uncertainty', self.folder, 'error', '--unit', 'fit', '--pair-seeds',
                'benchmarks/score', 'base-', 'try-')
        answer = run(*args, '--json')
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(json.loads(answer.stdout), explicit)
        self.assertIn('base-b', run(*args).stdout)
        self.assertNotEqual(run(*args, '--pair', *pairs[0]).returncode, 0)
        self.assertIn('once', run(*args, *args[-4:]).stderr)
        self.assertEqual(self.runs(), runs)

    def test_recurring_readings_are_paged_by_seed_and_traced_to_products(self):
        path = self.code/'score.py'
        path.write_text(path.read_text().replace('abs(number - constant)',
                                                "float(index) + int(arguments.name.startswith('try-') and index < 3)"))
        products = self.prepare()
        before = self.runs()
        page = v1.recurring_cases(self.folder, 'score', 'base-', 'try-', 'error', offset=1, limit=1)
        self.assertEqual([p['seed'] for p in page['pairs']], [3, 17])
        self.assertEqual(page['pairs'][0]['candidate']['run'], products['try-a']['run_id'])
        self.assertEqual((page['total'], page['rows'][0]['case'], page['truncated']), (3, 'case-1', True))
        args = ('cases', self.folder, 'score', '--pair-seeds', 'base-', 'try-', '--metric', 'error',
                '--offset', '1', '--limit', '1')
        answer = run(*args, '--json')
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(json.loads(answer.stdout), page)
        self.assertIn('Continue with --offset 2', run(*args).stdout)
        combined = v1.recurring_cases(self.folder, 'score', 'base-', 'try-', 'error',
                                      offset=1, limit=1, also_metrics=['seconds'])
        self.assertEqual(combined['pairs'], page['pairs'])
        self.assertEqual(sum(combined['overlap']['seconds'].values()), 3)
        multi = (*args, '--also-metric', 'seconds')
        self.assertEqual(json.loads(run(*multi, '--json').stdout), combined)
        self.assertIn('Among the 3 error losses', run(*multi).stdout)
        for metrics in ([], 'seconds', [''], [None], [{}], ['error'], ['seconds'] * 2, list('abcdefgh'), ['bad']):
            with self.subTest(metrics=metrics), self.assertRaises(ProjectError):
                v1.recurring_cases(self.folder, 'score', 'base-', 'try-', 'error', also_metrics=metrics)
        for conflict in [('--rank', 'value'), ('--baseline', 'x'), ('--group', 'a=b'),
                         ('--subject', 'try-b'), ('--pair-seeds', 'base-', 'try-')]:
            self.assertNotEqual(run(*args, *conflict).returncode, 0)
        self.assertEqual(self.runs(), before)
        path.write_text(path.read_text()+'\n')
        with self.assertRaisesRegex(ProjectError, 'built'):
            v1.recurring_cases(self.folder, 'score', 'base-', 'try-', 'error')
        with self.assertRaisesRegex(ProjectError, 'built'):
            v1.recurring_cases(self.folder, 'score', 'base-', 'try-', 'error', also_metrics=['seconds'])

    def test_invalid_or_overlapping_selectors(self):
        self.prepare()
        for left, right in [('base', 'base-'), ('try-', 'try-'), ('', 'try-'), ('x', 'y'),
                            ('base-a', 'try-'), (None, 'try-'), ('base*', 'try-')]:
            with self.subTest(left=left, right=right), self.assertRaises(ProjectError):
                self.compare(left, right)

    def test_repeated_seed_is_ambiguous(self):
        self.prepare((3, 3))
        with self.assertRaisesRegex(ProjectError, 'repeats seed 3'):
            self.compare()

    def test_different_seed_sets_are_never_intersected(self):
        self.prepare((3, 19))
        with self.assertRaisesRegex(ProjectError, '17.*19'):
            self.compare()

    def test_unknown_seed_is_not_inferred(self):
        self.prepare((None, 17))
        with self.assertRaisesRegex(ProjectError, 'integer seed'):
            self.compare()

    def test_shared_training_is_still_reported(self):
        self.prepare(shared=True)
        report = self.compare()
        self.assertEqual(len(report['shared_training_runs']), 2)
        self.assertIsNone(report['interval'])

    def test_held_subject_is_not_dropped(self):
        products = self.prepare(held='try-b')
        self.assertNotIn('try-b', products)
        with self.assertRaisesRegex(ProjectError, 'try-b'):
            self.compare()

    def test_refuse_missing_stale_or_damaged_products(self):
        with self.assertRaises(ProjectError):
            self.compare('fit-', 'zero')
        products = self.prepare()
        path = self.code/'score.py'
        original = path.read_bytes()
        path.write_bytes(original+b'\n')
        with self.assertRaisesRegex(ProjectError, 'built'):
            self.compare()
        path.write_bytes(original)
        self.assertEqual(self.compare()['units'], 2)
        damaged = Path(products['try-a']['directory'])/'values.json'
        damaged.chmod(0o644)
        damaged.write_bytes(b'{}')
        with self.assertRaises(ProjectError):
            self.compare()

    def test_tradeoff_captures_both_metrics_and_gates_both_intervals(self):
        path = self.code/'score.py'
        self.write_code('score.py', path.read_text().replace('time.perf_counter() - started', '1.0')
                        .replace('error = abs(number - constant)',
                                 "error = abs(number - constant) + (1 if arguments.name == 'try-b' else 0)"))
        products = self.prepare()
        runs = self.runs()
        pairs = [[products[name]['run_id'] for name in names] for names in
                 [('base-b', 'try-a'), ('base-a', 'try-b')]]
        report = v1.uncertainty(self.folder, 'error', pairs, unit='fit', interval_method='paired-t',
                                tradeoff='seconds')
        args = ('uncertainty', self.folder, 'error', '--pair-seeds', 'score', 'base-', 'try-', '--unit', 'fit',
                '--tradeoff', 'seconds', '--interval-method', 'paired-t')
        gate = run(*args, '--require-interval', '--json')
        self.assertEqual(gate.returncode, 3, gate.stderr)
        self.assertEqual(json.loads(gate.stdout), report)
        self.assertIsNotNone(report['interval'])
        self.assertIsNone(report['tradeoff']['interval'])
        self.assertEqual([r['seed'] for r in report['tradeoff']['rows']], [3, 17])
        self.assertEqual(report['tradeoff']['estimate']['difference'], 0)
        text = run(*args)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('seconds', text.stdout)
        self.assertIn('tied', text.stdout)
        self.assertEqual(self.runs(), runs)

    def test_verified_additive_breakdown_and_joint_interval_gate(self):
        from unittest.mock import patch
        path = self.code/'score.py'
        self.write_code('score.py', path.read_text().replace('time.perf_counter() - started', '1.0')
                        .replace("'seconds'", "'fixed'")
                        .replace('error = abs(number - constant)',
                                 "error = 5 + (1 if arguments.name == 'try-b' else 0)")
                        .replace("metric = 'unknown-metric'", """    values.append(dict(case=f'case-{index}', metric='rest', value=error-1))
metric = 'unknown-metric'"""))

        def parts(doc):
            doc['metrics'][1] = dict(id='fixed', title='Fixed', better='lower')
            doc['metrics'].append(dict(id='rest', title='Remainder', better='lower'))

        self.edit('benchmarks/score', parts)
        self.prepare()
        before = self.runs()
        pairs = v1.pair_seeds('score', 'base-', 'try-')
        kw = dict(unit='fit', interval_method='paired-t', components=['fixed', 'rest'])
        report = v1.uncertainty(self.folder, 'error', pairs, **kw)
        self.assertIsNotNone(report['interval'])
        self.assertIsNone(report['components'][0]['interval'])
        self.assertEqual(report['components'][1]['estimate'], dict(baseline=4., candidate=4.5, difference=.5))
        args = ('uncertainty', self.folder, 'error', '--unit', 'fit', '--pair-seeds', 'score', 'base-', 'try-',
                '--interval-method', 'paired-t', '--component', 'fixed', '--component', 'rest')
        response = run(*args, '--require-interval', '--json')
        self.assertEqual(response.returncode, 3, response.stderr)
        self.assertEqual(json.loads(response.stdout), report)
        self.assertIn('rest', run(*args).stdout)
        with patch('tuldok_project.study_runs.MAX_ROWS', 71):
            with self.assertRaisesRegex(ProjectError, '71'):
                v1.uncertainty(self.folder, 'error', pairs, **kw)
        self.assertEqual(before, self.runs())
