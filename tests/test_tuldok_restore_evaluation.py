"""Reinstate a verified earlier panel and the measurements used by normal builds."""
import json
from pathlib import Path
from unittest.mock import patch

from test_tuldok_project_assessment import policy
from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import replay, result_rows
from tuldok_project.errors import ProjectError

SCORE = 'benchmarks/score'


class RestoreEvaluation(BuildCase):
    def restore(self, *args):
        return run('restore-evaluation', self.folder, 'score', *args)

    def detour(self):
        original = (self.code / 'score.py').read_text()
        first = self.build(SCORE)
        self.assertTrue(first['ok'])
        earlier = self.products(SCORE)
        self.write_code('score.py', original.replace('abs(number - constant)', '1000.'))
        self.commit('Try a different evaluator.')
        self.assertTrue(self.build(SCORE)['ok'])
        self.write_code('score.py', original)
        self.commit('Return to earlier code.')
        self.assertEqual(self.plan(SCORE)['counts']['build'], 1)
        return first['plan_id'], earlier

    def snapshot(self):
        with self.opened() as project:
            summaries = project.result_summaries('score')
            observations = [project.result_values('score', name) for name in ('fit-a', 'zero')]
        return self.runs(), self.products(), summaries, observations

    def test_restore_reuses_ids_and_measurements_and_is_repeatable(self):
        plan, earlier = self.detour()
        history = self.runs()
        before = self.products(SCORE)
        answer = self.restore('--expect-plan', plan, '--json')
        self.assertEqual(answer.returncode, 0, answer.stderr)
        report = json.loads(answer.stdout)
        self.assertEqual(report['plan_id'], plan)
        self.assertEqual(report['previous'], {p['subject']: p['run_id'] for p in before})
        self.assertTrue(all(p['current'] for p in report['products']))
        self.assertEqual(self.products(SCORE), earlier)
        self.assertEqual(self.plan(SCORE)['counts']['build'], 0)
        self.assertEqual(self.build(SCORE)['steps'], [])
        self.assertEqual(self.runs(), history)
        with self.opened() as project:
            for product in earlier:
                name = product['subject']
                saved = json.loads((Path(product['directory'])/'values.json').read_text())
                desired = [v['value'] for v in saved['values'] if v['metric']=='error']
                mean = project.result_summaries('score', subject=name, metric='error')[0].row.mean
                self.assertAlmostEqual(mean, sum(desired)/len(desired))
        state = self.snapshot()
        again = self.restore()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn('already current', again.stdout)
        self.assertEqual(self.snapshot(), state)

    def test_wrong_plan_damaged_file_dirty_source_and_retrained_input_refuse(self):
        _, earlier = self.detour()
        before = self.snapshot()
        self.assertNotEqual(self.restore('--expect-plan', 'a'*32).returncode, 0)
        source = self.code/'score.py'
        clean = source.read_text()
        source.write_text(clean+'\n')
        self.assertNotEqual(self.restore().returncode, 0)
        source.write_text(clean)
        path = Path(earlier[-1]['directory'])/'values.json'
        original = path.read_bytes()
        path.write_bytes(original.replace(b'case-0', b'case-z'))
        self.assertNotEqual(self.restore().returncode, 0)
        path.write_bytes(original)
        self.assertEqual(self.snapshot(), before)
        original = (self.code/'train.py').read_text()
        for source in (original+'\n', original):
            self.write_code('train.py', source)
            self.commit('Change the training source.')
            self.assertTrue(self.build('recipes/fit-a')['ok'])
        self.assertIn('No matching', self.restore().stderr)

    def test_manual_values_are_never_discarded(self):
        _, earlier = self.detour()
        with self.opened() as project:
            project.import_values((Path(earlier[0]['directory'])/'values.json').read_bytes())
        before = self.snapshot()
        refused = self.restore('--json')
        self.assertEqual(refused.returncode, 1, refused.stderr)
        self.assertIn('imported', refused.stderr)
        self.assertFalse(refused.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_partial_history_requires_one_complete_plan(self):
        original = self.build(SCORE)['plan_id']
        first = self.products(SCORE)
        self.edit(SCORE, lambda doc: doc['subjects'][1].update(argument='constant:1'))
        self.commit('Change only one benchmark subject.')
        self.assertEqual(len(self.build(SCORE)['steps']), 1)
        self.assertIn('No matching', self.restore().stderr)
        self.edit(SCORE, lambda doc: doc['subjects'][1].update(argument='constant:0'))
        self.commit('Restore the first subject definition.')
        with self.opened() as project, project._connection.transaction():
            answer = replay.restore_evaluation(project, SCORE)
            self.assertEqual(answer['plan_id'], original)
            self.assertIsNone(project._execute("SELECT to_regclass('pg_temp.result_values')").fetchone()[0])
            self.assertTrue(all(p['current'] for p in replay.matching_evaluations(project, SCORE)['products']))
        self.assertEqual(self.products(SCORE), first)
        self.assertEqual(self.plan(SCORE)['counts']['build'], 0)

    def test_edit_during_switch_preserves_writer_and_rolls_back(self):
        self.detour()
        before = self.snapshot()
        real = result_rows.Measurements.restore
        source = self.code/'score.py'
        edit = source.read_text() + '\n# edit during restore\n'

        def edit_after_copy(cache, benchmark, subjects):
            real(cache, benchmark, subjects)
            source.write_text(edit)

        with self.opened() as project, patch.object(result_rows.Measurements, 'restore', edit_after_copy):
            with self.assertRaisesRegex(ProjectError, 'committed source'):
                replay.restore_evaluation(project, SCORE)
        self.assertEqual(source.read_text(), edit)
        self.assertEqual(self.snapshot(), before)

    def test_post_selection_failure_rolls_back_including_nested_transaction(self):
        _, earlier = self.detour()
        before = self.snapshot()
        with self.opened() as project, project._connection.transaction():
            real = result_rows.Measurements.restore

            def fail(cache, benchmark, subjects):
                real(cache, benchmark, subjects)
                self.assertEqual(project._execute(
                    'SELECT count(*) FROM {schema}.products WHERE current AND run_id = ANY(%s)',
                    ([p['run_id'] for p in earlier],)).fetchone()[0], 2)
                raise RuntimeError('after copying')

            with patch.object(result_rows.Measurements, 'restore', fail), self.assertRaisesRegex(RuntimeError, 'copying'):
                replay.restore_evaluation(project, SCORE)
            self.assertIsNone(project._execute("SELECT to_regclass('pg_temp.result_values')").fetchone()[0])
        self.assertEqual(self.snapshot(), before)

    def test_assessment_does_not_publish_or_modify_the_saved_csv(self):
        self.edit(SCORE, lambda doc: doc.update(assessment=policy()))
        self.commit('Protect publication.')
        self.assertTrue(self.build(SCORE)['ok'])
        with self.opened() as project:
            project.save(publish_results='score')
        self.commit('Publish original results.')
        path = self.folder/'results/score.csv'
        publication = path.read_bytes()
        self.detour()
        answer = self.restore()
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(path.read_bytes(), publication)
        self.assertEqual(self.plan(SCORE)['counts']['build'], 0)
