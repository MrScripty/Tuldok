"""A working-file retry can reuse checked commands without becoming a committed reproduction."""
import json
from pathlib import Path
from unittest.mock import patch

from test_tuldok_project_assessment import policy
from test_tuldok_project_build_requests import AGENT, RequestCase
from test_tuldok_project_cli import run
from tuldok_project import builds, dependencies, launcher, plan, store, v1

SCORE, TRAIN, DATA = 'benchmarks/score', 'recipes/fit-a', 'datasets/numbers'


class WorkingRetry(RequestCase):
    def setUp(self):
        super().setUp()
        self.edit(SCORE, lambda d: d.update(assessment=policy()))
        self.commit('Declare the score criteria.')

    def review(self, **options):
        with self.opened() as project:
            return plan.review(project, [SCORE], working_files=True, **options)

    def execute(self, made, **options):
        return builds.execute(self.folder, made, confirm=lambda _: True, scratch=True, **options)

    def jobs(self):
        return [step['reference'] for step in self.review()['steps'] if step['action'] == 'build']

    def change(self, name):
        with (self.code / name).open('a') as stream:
            stream.write('\n# working edit\n')

    def test_failed_evaluator_retries_only_the_evaluator_and_cannot_attest_a_result(self):
        script = self.code / 'score.py'
        original = script.read_text()
        script.write_text('import os\nos.environ["TULDOK_SNAPSHOT_COMMIT"]\n' + original)
        first = self.execute(self.review())
        self.assertEqual([s['state'] for s in first['steps']], ['succeeded', 'succeeded', 'failed'])
        script.write_text(original)
        self.change('hold.py')
        self.assertEqual(self.jobs(), [SCORE])
        completed = self.execute(self.review())
        self.assertTrue(completed['ok'], completed)
        self.assertEqual([s['reference'] for s in completed['steps']], [SCORE, SCORE])
        before = self.runs()
        with patch.object(dependencies, 'capture', wraps=dependencies.capture) as capture:
            retry = self.review()
            self.assertEqual(capture.call_count, 3)
        self.assertEqual(retry['counts']['build'], 0)
        self.assertEqual(self.execute(retry)['steps'], [])
        cli = run('plan', self.folder, SCORE, '--scratch', '--json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        with v1.Project(self.folder) as client:
            self.assertEqual(client.plan(SCORE, scratch=True)['review'], json.loads(cli.stdout)['review'])
            self.assertEqual(client.call('assess', benchmark='score')['reproduction'], 'pending')
            with self.assertRaises(v1.Error):
                client.evidence([SCORE])
            self.assertEqual(client.plan(SCORE, recover=True)['counts']['build'], 3)
        with self.opened() as project, self.assertRaises(store.ProjectError):
            project.save(publish_results='score')
        self.assertEqual(self.runs(), before)
        self.change('train.py')
        self.assertEqual(self.jobs(), [TRAIN, SCORE])
        self.change('make_data.py')
        self.assertEqual(self.jobs(), [DATA, TRAIN, SCORE])

    def test_changed_overrides_and_missing_sources_are_not_reusable(self):
        original = dict(LABEL='private-local-value')
        made = self.review(extra_env=original)
        self.assertNotIn(original['LABEL'], json.dumps(made))
        self.assertTrue(self.execute(made, extra_env=original)['ok'])
        self.assertEqual(self.jobs(), [DATA, TRAIN, SCORE])
        cmd = run('plan', self.folder, SCORE, '--scratch', '--env', 'LABEL=' + original['LABEL'], '--json')
        self.assertEqual(cmd.returncode, 0, cmd.stderr)
        self.assertEqual(json.loads(cmd.stdout)['counts']['build'], 0)
        self.assertNotIn(original['LABEL'], cmd.stdout)
        (self.code / 'make_data.py').unlink()
        with self.assertRaisesRegex(store.ProjectError, 'make_data.py'):
            self.review(extra_env=original)
        with patch.object(dependencies, 'capture', side_effect=AssertionError):
            self.assertEqual(self.states()[DATA], 'built')

    def test_legacy_missing_evidence_and_damaged_products(self):
        self.assertTrue(self.execute(self.review())['ok'])
        with self.opened() as project:
            project._execute('UPDATE {schema}.runs SET dependencies = NULL WHERE reference = %s', (TRAIN,))
        self.assertEqual(self.jobs(), [TRAIN, SCORE])
        Path(self.products(DATA)[0]['directory'], 'numbers.json').unlink()
        self.assertEqual(self.jobs(), [DATA, TRAIN, SCORE])

    def test_missing_prerequisite_at_subject_selection_refuses_the_build(self):
        self.assertTrue(self.execute(self.review())['ok'])
        self.change('score.py')
        before = self.runs()
        made = self.review()
        (self.code / 'make_data.py').unlink()
        with self.assertRaisesRegex(store.ProjectError, 'make_data.py'):
            self.execute(made)
        self.assertEqual(self.runs(), before)

    def test_mode_and_source_changes_do_not_inherit_an_approval(self):
        served = self.service(start=False)
        args = dict(targets=[SCORE], scratch=True)
        chosen = self.call(served, 'plan', args, actor=AGENT)
        self.assertEqual(self.refused(served, 'request_build', dict(targets=[SCORE], review=chosen['review']),
                                      actor=AGENT).code, 'stale')
        asked = self.call(served, 'request_build', dict(args, review=chosen['review']), actor=AGENT)
        self.assertIsNone(asked['covers']['commit'])
        self.change('train.py')
        self.assertEqual(self.refused(served, 'approve_build', dict(request=asked['id'])).code, 'stale')
        with self.assertRaisesRegex(store.ProjectError, 'mode'):
            builds.execute(self.folder, self.review(), confirm=lambda _: True)
        with self.assertRaisesRegex(store.ProjectError, 'mode'):
            self.execute(self.plan(SCORE))
        self.assertFalse(self.runs())

    def test_before_launch_during_run_and_after_zero_job_review(self):
        reviewed = self.review()
        self.change('make_data.py')
        with patch.object(launcher, 'run', side_effect=AssertionError) as start:
            refused = self.execute(reviewed)
            start.assert_not_called()
        self.assertFalse(refused['ok'])
        original = launcher.run

        def edit_after(*args, **kwargs):
            result = original(*args, **kwargs)
            self.change('make_data.py')
            return result

        with patch.object(launcher, 'run', side_effect=edit_after):
            self.assertFalse(self.execute(self.review())['ok'])
        self.assertFalse(self.products())
        self.assertTrue(self.execute(self.review())['ok'])
        ready = self.review()
        self.change('score.py')
        with self.assertRaisesRegex(store.ProjectError, 'changed'):
            self.execute(ready)

    def test_repair_one_subject_and_refuse_a_replaced_sibling(self):
        self.assertTrue(self.execute(self.review())['ok'])
        with v1.Project(self.folder) as client:
            with self.assertRaisesRegex(v1.Error, 'Retry keys'):
                client.submit(client.plan(SCORE, scratch=True), key='a' * 32)
        products = {p['subject']: Path(p['directory'], 'values.json') for p in self.products(SCORE)}
        products['fit-a'].unlink()
        one = self.review()
        self.assertEqual(one['steps'][-1]['subjects']['run'], ['fit-a'])
        done = self.execute(one)
        self.assertEqual([(s['subject'], s['state']) for s in done['steps']], [('fit-a', 'succeeded')])
        products['zero'].unlink()
        stale = self.review()
        self.change('score.py')
        self.assertTrue(self.execute(self.review())['ok'])
        with self.assertRaisesRegex(store.ProjectError, 'new subject run'):
            self.execute(stale)

    def test_deferred_worker_replans_the_same_retry(self):
        self.assertTrue(self.execute(self.review())['ok'])
        self.change('score.py')
        served = self.service()
        args = dict(targets=[SCORE], scratch=True)
        chosen = self.call(served, 'plan', args, actor=AGENT)
        asked = self.call(served, 'request_build', dict(args, review=chosen['review']), actor=AGENT)
        preview = self.call(served, 'build_request', dict(request=asked['id'], preview=True))
        self.assertEqual(preview['preview']['counts']['build'], 1)
        self.call(served, 'approve_build', dict(request=asked['id']))
        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'succeeded', done)
        self.assertEqual([r['reference'] for r in done['runs']], [SCORE, SCORE])
        self.assertEqual(self.jobs(), [])
