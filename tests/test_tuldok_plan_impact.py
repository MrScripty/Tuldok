"""A compact first look at a plan never serves as a build review."""
import json
import unittest
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import plan_impact, v1


def step(kind, action, n=0, **more):
    resources = dict(disk_gb=.25, wall_hours=.1666)
    return dict(reference=f'{kind}s/run-{n}', kind=kind, action=action, state='test', resources=resources,
                reasons=[], blocked_by=[], blocked_by_more=0, command=['sensitive-command'], **more)


def summary(steps, **more):
    counts = {a: sum(s['action'] == a for s in steps) for a in ('build', 'set-up', 'blocked', 'ready', 'built')}
    full = dict(targets=['benchmarks/test'], every=False, counts=counts, buildable=True, gpu_steps=0,
                steps=steps, blocked_targets=[], notes=['review this warning'], review='approval-token', **more)
    before = json.dumps(full)
    view = plan_impact.summarize(full)
    assert json.dumps(full) == before
    return view


class Impact(unittest.TestCase):
    def test_pending_benchmark_and_partially_reused_work(self):
        benchmark = step('benchmark', 'build', subjects=dict(run=list(range(120)), skipped=[], reuses_scratch=True))
        benchmark['reasons'] = [f'subject {n}' for n in range(120)]
        result = summary([step('recipe', 'built', i) for i in range(24)]+[benchmark])
        self.assertEqual(result['by_kind']['recipe'], {'built': 24})
        self.assertEqual(result['evaluations'], 120)
        self.assertEqual(result['limits']['launches'], 120)
        self.assertEqual(result['limits']['disk_gb'], 30)
        self.assertAlmostEqual(result['limits']['wall_hours'], 19.992)
        self.assertTrue(result['exploratory_reuse'])
        self.assertEqual(result['examples'][0]['more_reasons'], 118)
        self.assertNotIn('approval-token', json.dumps(result))
        self.assertNotIn('sensitive-command', json.dumps(result))
        self.assertEqual(result['notes'], ['review this warning'])

    def test_visible_blockers_partial_declarations_and_sweep_bound(self):
        sweep = step('sweep', 'build', trials=5, trial_resources=dict(disk_gb=None, wall_hours=.1))
        skipped = [dict(name='lost', recipe='recipes/x', reason='blocked')]
        blocked = step('benchmark', 'blocked', subjects=dict(run=[], skipped=skipped))
        blocked['blocked_by'] = [dict(reference='recipes/x', reason='missing weights', rebuild='no')]
        blocked['blocked_by_more'] = 9
        result = summary([step('recipe', 'build', i) for i in range(12)] + [sweep, blocked],
                         request_problem='local only', scratch=True)
        self.assertEqual(result['examples'][0]['action'], 'blocked')
        self.assertEqual(result['examples'][0]['more_causes'], 9)
        self.assertEqual(result['examples'][0]['causes'][0]['reason'], 'missing weights')
        self.assertEqual(result['skipped'], 1)
        self.assertEqual(result['more_definitions'], 6)
        self.assertEqual(result['trial_cap'], 5)
        self.assertEqual(result['limits']['disk_unknown'], 5)
        self.assertEqual(result['limits']['launches'], 17)
        self.assertEqual(result['request_problem'], 'local only')
        self.assertTrue(result['scratch'])


class ImpactProject(BuildCase):
    def test_cli_and_python_setup_build_reuse_and_edit(self):
        args = ['plan', self.folder, 'benchmarks/score', '--impact']
        with v1.Project(self.folder) as project, patch.object(project, 'call', wraps=project.call) as read:
            result = project.plan('benchmarks/score', impact=True)
            self.assertEqual(read.call_count, 1)
            self.assertNotIn('review', result)
            with self.assertRaisesRegex(v1.Error, 'review ID'):
                project.submit(result, key='impact')
            self.assertEqual(read.call_count, 1)
            self.assertRaises(v1.Error, project.plan, 'benchmarks/score', impact=1)
        self.assertEqual(result['evaluations'], 2)
        self.assertEqual(result['by_kind']['recipe'], {'build': 1})
        self.assertIn('Pending evaluations', run(*args).stdout)
        path = self.temporary/'review.json'
        self.assertEqual(run(*args, '--save-review', path).returncode, 2)
        self.assertFalse(path.exists())
        self.assertEqual(self.runs(), [])
        self.build_all()
        runs = self.runs()
        reused = json.loads(run(*args, '--json').stdout)
        self.assertEqual(reused['limits']['launches'], 0)
        self.assertEqual(reused['evaluations'], 0)
        self.assertEqual(reused['examples'], [])
        self.write_code('score.py', (self.code/'score.py').read_text()+'\n# evaluator edit\n')
        self.commit('Change evaluation only')
        edited = json.loads(run(*args, '--json').stdout)
        self.assertEqual(edited['limits']['launches'], 2)
        self.assertEqual(edited['by_kind']['recipe'], {'built': 1})
        self.assertEqual([s['reference'] for s in edited['examples']], ['benchmarks/score'])
        self.assertEqual(self.runs(), runs)
