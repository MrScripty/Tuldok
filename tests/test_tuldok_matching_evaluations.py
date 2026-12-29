"""Find a verified historical benchmark without making it current."""
import json
from pathlib import Path

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import replay, service
from tuldok_project.errors import ProjectError

SCORE = 'benchmarks/score'


class Matching(BuildCase):
    def match(self, *args):
        return run('products', self.folder, SCORE, '--matching', *args)

    def detour(self):
        original = (self.code / 'score.py').read_text()
        initial = self.build(SCORE)
        self.assertTrue(initial['ok'])
        rows = self.products(SCORE)
        self.write_code('score.py', original.replace('abs(number - constant)', '1000.'))
        self.commit('Try another metric.')
        self.assertTrue(self.build(SCORE)['ok'])
        self.assertNotEqual(rows, self.products(SCORE))
        self.write_code('score.py', original)
        self.commit('Return to the original metric.')
        return initial['plan_id'], rows

    def preview(self, scopes=('inspect',), **choices):
        args = dict(benchmark='score', subject='zero', metric='error')
        return service.Service(self.folder).call('matching_cases', {**args, **choices},
                                                 dict(kind='agent', scopes=scopes))

    def test_preview_uses_the_earlier_rows_and_keeps_active_scores(self):
        plan, products = self.detour()
        original = next(p for p in products if p['subject'] == 'zero')
        values = json.loads((Path(original['directory']) / 'values.json').read_text())['values']
        expected = sorted((r for r in values if r['metric'] == 'error'), key=lambda r: (-r['value'], r['case']))
        history = self.runs(), self.products(), self.status()
        report = self.preview()
        self.assertEqual((report['plan_id'], report['checked'], report['current']), (plan, 2, False))
        self.assertEqual(self.preview(from_plan=plan), dict(report, checked=1))
        with self.assertRaises(ProjectError):
            self.preview(from_plan='a' * 32)
        self.assertEqual((report['run'], report['commit']), (original['run_id'], original['commit']))
        self.assertEqual((report['count'], report['unavailable'], report['better']), (6, 0, 'lower'))
        self.assertEqual(report['rows'], [dict(case=r['case'], value=r['value'], group='', reason=None)
                                          for r in expected[:5]])
        self.assertNotIn(original['directory'], json.dumps(report))
        self.assertNotIn('env', report)
        self.assertEqual((self.runs(), self.products(), self.status()), history)
        with self.opened() as project:
            self.assertEqual(project.result_summaries('score', subject='zero', metric='error')[0].row.mean, 1000.)
        for args, code in [(dict(scopes=()), 'forbidden'), (dict(subject='missing'), 'not-found'),
                           (dict(metric='missing'), 'not-found'), (dict(limit=99), 'invalid')]:
            with self.subTest(args=args), self.assertRaises(ProjectError) as error:
                self.preview(**args)
            self.assertEqual(error.exception.code, code)
        # A damaged peer must invalidate the entire panel.
        peer = next(p for p in products if p['subject'] != 'zero')
        (Path(peer['directory']) / 'values.json').write_text('{}')
        with self.assertRaises(ProjectError):
            self.preview()

    def test_preview_shows_lowest_first_with_groups_and_missing_values_last(self):
        self.edit(SCORE, lambda d: d['metrics'][0].update(better='higher'))
        self.edit(SCORE, lambda d: d.update(summary=dict(group_by=['view'])))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source.replace("metric = 'unknown-metric'", """
for row in values:
    row['group'] = {'view': 'left'}
for index, row in enumerate(values[::2]):
    if index > 1:
        row.update(value=None, reason='No prediction')
metric = 'unknown-metric'"""))
        self.commit('Prefer higher scores and leave some cases unavailable.')
        self.assertTrue(self.build(SCORE)['ok'])
        report = self.preview()
        self.assertTrue(report['current'])
        self.assertEqual((report['count'], report['unavailable'], report['better']), (2, 4, 'higher'))
        self.assertEqual([r['group'] for r in report['rows']], ['view=left'] * 5)
        first, second, *missing = report['rows']
        self.assertLess(first['value'], second['value'])
        self.assertEqual([r['reason'] for r in missing], ['No prediction'] * 3)
        with self.opened() as project:
            with project._connection.transaction(force_rollback=True):
                self.assertEqual(replay.matching_cases(project, SCORE, 'zero', 'error'), report)
                with self.assertRaises(ProjectError):
                    replay.matching_cases(project, SCORE, 'zero', 'bad')
                self.assertIsNone(project._execute("SELECT to_regclass('pg_temp.result_values')").fetchone()[0])

    def test_complete_previous_panel_is_readable_and_exportable_without_promotion(self):
        plan, rows = self.detour()
        history = self.runs(), self.products(), self.status()
        answer = self.match('--json')
        self.assertEqual(answer.returncode, 0, answer.stderr)
        result = json.loads(answer.stdout)
        self.assertEqual(result['plan_id'], plan)
        self.assertEqual(result['checked'], 2)
        self.assertEqual([r['run_id'] for r in result['products']], [r['run_id'] for r in rows])
        for saved, matched in zip(rows, result['products'], strict=True):
            self.assertEqual(saved['directory'], matched['directory'])
            self.assertEqual(saved['commit'], matched['commit'])
            self.assertFalse(matched['current'])
        self.assertIn('Current products unchanged', self.match().stdout)
        copy = self.temporary / 'retained'
        saved = self.match('--save-to', copy)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        verified = run('verify-products', copy, '--json')
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual([r['run_id'] for r in json.loads(verified.stdout)['products']], [r['run_id'] for r in rows])
        self.assertEqual((self.runs(), self.products(), self.status()), history)

    def test_refuse_dirty_source_and_changed_output_bytes(self):
        _, rows = self.detour()
        source = (self.code / 'score.py').read_bytes()
        (self.code / 'score.py').write_bytes(source + b'\n')
        self.assertNotEqual(self.match().returncode, 0)
        (self.code / 'score.py').write_bytes(source)
        output = Path(rows[-1]['directory']) / 'values.json'
        raw = output.read_bytes()
        output.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        failure = self.match('--json')
        self.assertNotEqual(failure.returncode, 0)
        self.assertFalse(failure.stdout)

    def test_identical_rebuilt_input_is_a_different_fit(self):
        self.detour()
        original = (self.code / 'train.py').read_text()
        self.write_code('train.py', original + '\n')
        self.commit('Change fit.')
        self.assertTrue(self.build('recipes/fit-a')['ok'])
        self.write_code('train.py', original)
        self.commit('Restore fit.')
        self.assertTrue(self.build('recipes/fit-a')['ok'])
        self.assertIn('No matching', self.match().stderr)

    def test_skip_a_partial_plan_and_never_assemble_one_from_separate_plans(self):
        original = self.build(SCORE)['plan_id']
        self.edit(SCORE, lambda d: d['subjects'][1].update(argument='constant:1'))
        self.commit('Change just one subject.')
        self.assertEqual(len(self.build(SCORE)['steps']), 1)
        self.assertIn('No matching', self.match().stderr)
        self.edit(SCORE, lambda d: d['subjects'][1].update(argument='constant:0'))
        self.commit('Restore the earlier subject.')
        answer = self.match('--json')
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(json.loads(answer.stdout)['plan_id'], original)

    def test_corrupt_measurement_identity_and_rollback(self):
        self.build_all()
        with self.opened() as project:
            with project._connection.transaction(force_rollback=True):
                replay.matching_evaluations(project, SCORE)
                self.assertIsNone(project._execute("SELECT to_regclass('pg_temp.result_values')").fetchone()[0])
                project._execute("UPDATE {schema}.runs SET measurement_identity = 'wrong' WHERE subject = 'zero'")
                with self.assertRaises(ProjectError):
                    replay.matching_evaluations(project, SCORE)
                self.assertIsNone(project._execute("SELECT to_regclass('pg_temp.result_values')").fetchone()[0])

    def test_scratch_and_scratch_upstream_cannot_supply_a_match(self):
        scratch = self.build(SCORE, scratch=True)
        self.assertTrue(scratch['ok'])
        self.assertEqual(self.match('--from-plan', scratch['plan_id']).returncode, 1)
        self.assertIn('No matching', self.match().stderr)
        self.write_code('train.py', (self.code / 'train.py').read_text() + '\n')
        self.commit('Require a fresh fit.')
        self.assertTrue(self.build(SCORE)['ok'])
        self.assertNotEqual(self.match().returncode, 0)  # The underlying dataset is still scratch.

    def test_damaged_current_fit_refuses_even_a_complete_earlier_panel(self):
        self.detour()
        model, = self.products('recipes/fit-a')
        path = Path(model['directory']) / 'weights.json'
        path.write_bytes(b' ' * path.stat().st_size)
        destination = self.temporary / 'no-copy'
        self.assertNotEqual(self.match('--save-to', destination).returncode, 0)
        self.assertFalse(destination.exists())

    def test_current_panel_and_invalid_targets(self):
        for args in [(), ('recipes/fit-a',), ('benchmarks/unknown',)]:
            self.assertNotEqual(run('products', self.folder, *args, '--matching').returncode, 0)
        self.assertIn('No matching', self.match().stderr)
        self.assertTrue(self.build(SCORE)['ok'])
        result = json.loads(self.match('--json').stdout)
        self.assertEqual(result['checked'], 1)
        self.assertEqual(len(result['products']), 2)
        self.assertTrue(all(r['current'] for r in result['products']))

    def test_evaluator_override_cannot_pass_for_the_declared_environment(self):
        self.edit(SCORE, lambda doc: doc['run'].update(env={'MODE': 'baseline'}))
        self.commit('Declare the mode.')
        self.assertTrue(self.build(SCORE, extra_env={'MODE': 'variant'})['ok'])
        self.assertIn('No matching', self.match().stderr)
        self.write_code('score.py', (self.code / 'score.py').read_text() + '\n')
        self.commit('New evaluator.')
        self.assertTrue(self.build(SCORE, extra_env={'EXTRA_MODE': 'private-value'})['ok'])
        refused = self.match()
        self.assertIn('No matching', refused.stderr)
        self.assertNotIn('private-value', refused.stderr)
