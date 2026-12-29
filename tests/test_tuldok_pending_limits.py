"""A benchmark is one graph node but may launch many commands."""
import unittest

from tuldok_project import plan, run_limits
from tuldok_project.__main__ import _totals


def step(kind, disk=None, wall=None, count=1):
    resources = dict(disk_gb=disk, wall_hours=wall)
    item = dict(kind=kind, action='build', resources=resources, limits=run_limits.for_run(resources), estimate=None)
    if kind == 'benchmark':
        item['subjects'] = dict(run=list(range(count)))
    elif kind == 'sweep':
        item.update(trials=count, trial_resources=resources, resources=dict(wall_hours=2, disk_gb=None))
    return item


class PendingLimits(unittest.TestCase):
    def test_one_definition_and_120_pending_evaluations(self):
        steps = [step('benchmark', .25, .1666, 120)]
        made = dict(steps=steps, counts=dict(build=1), gpu_steps=0, disk_gb=.25,
                    disk_unknown=0, wall_hours=.1666, wall_unknown=0)
        note = plan._storage_advice(steps, 31_000_000_000)
        self.assertIn('120 pending evaluations', note)
        self.assertIn('19.992', plan.launch_summary(steps))
        text = ' '.join(_totals(made))
        self.assertIn('120', text)
        self.assertIn('30 GB', text)
        self.assertIn('19.992', text)
        self.assertEqual(made['disk_gb'], .25)

    def test_pending_only_and_partial_declarations(self):
        steps = [step('recipe', .5), step('benchmark', 2, 1, 2), step('benchmark', 5, 5, 0),
                 dict(action='built'), dict(action='blocked'), step('sweep', None, .25, 4)]
        steps[1]['estimate'] = dict(disk_bytes=10**10, wall_seconds=300)
        totals = plan.launch_totals(steps)
        self.assertEqual(totals, dict(launches=7, disk_gb=4.5, disk_unknown=4, wall_hours=3, wall_unknown=1))
        self.assertIn('Allow 10.5 GB', plan._storage_advice(steps, None))
        steps[1]['subjects']['run'].pop()
        self.assertEqual(plan.launch_totals(steps)['disk_gb'], 2.5)

    def test_partial_preview_never_sums_a_subset_or_multiplies_the_sweep_budget(self):
        for kind, key in [('benchmark', 'subjects'), ('sweep', 'trials'), ('sweep', 'trial_resources')]:
            partial = step(kind, 2, 3, 5)
            del partial[key]
            with self.subTest(key=key):
                text = plan.launch_summary([step('benchmark', .5, 1, 2), partial])
                self.assertIn('unavailable', text)
                self.assertNotIn('sum to', text)

    def test_no_pending_runs(self):
        self.assertEqual(plan.launch_totals([step('benchmark', count=0)])['launches'], 0)
