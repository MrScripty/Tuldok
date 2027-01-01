"""A full evaluation repeat has barriers, shared fits and no training counters."""
import json
import unittest

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import store, v1

SCORE = 'benchmarks/score'


class Groups(unittest.TestCase):
    def test_barriers_and_tail(self):
        from tuldok_project.evaluation_budget import group_durations
        times = [9, 8, 2, 3, 7]
        self.assertEqual(group_durations(times, 2), [9, 3, 7])
        self.assertEqual(group_durations(times, 1), times)
        self.assertEqual(group_durations(times, 4), [9, 7])


class Repeat(BuildCase):
    def pilot(self):
        self.assertTrue(self.build(SCORE)['ok'])
        return self.products(SCORE)[0]['run_id']

    def test_forecast_and_compare_from_earlier_plan_without_rebuilding(self):
        first = self.pilot()
        report = v1.budget(self.folder, [first[:12]], evaluation_jobs=1)
        self.assertEqual(report['format'], v1.capabilities()['work_budget']['evaluation_format'])
        self.assertEqual(report['subjects'], 2)
        self.assertEqual(report['pilot']['run'], first)
        self.assertGreater(report['forecast']['seconds'], 0)
        self.assertEqual(report['forecast']['repeats'], int(28800 / report['forecast']['seconds']))
        self.write_code('score.py', (self.code / 'score.py').read_text() + '\n# Repeat.\n')
        self.commit('Repeat the evaluation.')
        second = self.pilot()
        before = self.runs()
        args = ('budget', self.folder, first, '--evaluation-jobs', '1', '--actual', second)
        result = run(*args, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        checked = json.loads(result.stdout)
        actual = checked.pop('actual')
        self.assertEqual(checked, report)
        self.assertTrue(actual['sources_changed'])
        self.assertEqual(actual['bytes_error'], report['forecast']['bytes'] - actual['bytes'])
        self.assertEqual(report['group_seconds']['count'], 2)
        self.assertTrue(report['pilot_matches_schedule'])
        self.assertAlmostEqual(actual['seconds_error'], report['forecast']['seconds'] - actual['seconds'])
        self.assertIn('complete repeats', run(*args).stdout)
        self.assertNotEqual(run(*args, '--evaluation-jobs', '1').returncode, 0)
        self.assertEqual(self.runs(), before)
        with self.assertRaisesRegex(store.ProjectError, 'group timing'):
            v1.budget(self.folder, [first], actual=second, evaluation_jobs=2)
        from tuldok_project import work_budget
        for field, value, reason in [('inputs', "jsonb_set(inputs, '{{data,run_id}}', to_jsonb('other'::text))",
                                      'same recorded input'), ('environment', 'NULL', 'recorded environment')]:
            with self.opened() as project, project._connection.transaction(force_rollback=True):
                project._execute('UPDATE {schema}.runs SET ' + field + ' = ' + value + ' WHERE id = %s', (second,))
                with self.assertRaisesRegex(store.ProjectError, reason):
                    work_budget.budget(project, [first], actual=second, evaluation_jobs=1)

    def test_reject_mixed_options_partial_or_inconsistent_evidence(self):
        first = self.pilot()
        for options in [dict(evaluation_jobs=n) for n in (False, 0, 5, 1.0)] + [
                dict(units=3), dict(repeats=True), dict(verify=[]), dict(flops=1),
                dict(checkpoint_every=[2]), dict(actual=first)]:
            with self.subTest(options=options), self.assertRaises(store.ProjectError):
                v1.budget(self.folder, [first], **{'evaluation_jobs': 2, **options})
        for ids in ([first, first], [self.products('recipes/fit-a')[0]['run_id']]):
            with self.assertRaises(store.ProjectError):
                v1.budget(self.folder, ids, evaluation_jobs=1)
        for change in ('scratch = true', 'finished_at = started_at', "state = 'failed'", 'bytes = NULL',
                       "definition = 'invalid'", "definition = (definition::jsonb - 'run')::text",
                       "inputs = jsonb_build_object()", "plan_id = 'other'"):
            with self.subTest(change=change), self.opened() as project:
                from tuldok_project import work_budget
                with project._connection.transaction(force_rollback=True):
                    project._execute('UPDATE {schema}.runs SET ' + change + ' WHERE id = %s', (first,))
                    with self.assertRaises(store.ProjectError):
                        work_budget.budget(project, [first], evaluation_jobs=2)

    def test_reject_parallel_gpu_projection_without_launching_on_gpu(self):
        from tuldok_project import work_budget
        first = self.pilot()
        with self.opened() as project, project._connection.transaction(force_rollback=True):
            project._execute("""UPDATE {schema}.runs
                                SET definition = jsonb_set(definition::jsonb, '{{run,resources}}',
                                                           jsonb_build_object('gpu', true))::text
                                WHERE reference = %s""", (SCORE,))
            with self.assertRaisesRegex(store.ProjectError, 'serially'):
                work_budget.budget(project, [first], evaluation_jobs=2)
            self.assertEqual(work_budget.budget(project, [first], evaluation_jobs=1)['subjects'], 2)
