"""Compare checkpoint budget predictions to step-by-step failures and rotation."""
import unittest
from unittest.mock import patch

from tuldok_log import work
from tuldok_project import work_budget
from tuldok_project.errors import ProjectError


def pilot(keep=2):
    # 14 updates including warmup, two saves costing three seconds each.
    phase = dict(every=5, offset=2, skip_last=True, keep_last=keep,
                 count=2, elapsed_ns=6_000_000_000, retained_bytes=200)
    window = dict(format=work.GROWING, workload='flow', unit='images', batch_size=5,
                  context_length=None, timing='host', precision='fp32', steps=12, units=60,
                  elapsed_ns=18_000_000_000, compute_ns=11_000_000_000, data_wait_ns=0,
                  training=work.TrainingCost('flow', 'base', 10, 2).report(12),
                  phases={'checkpoint': phase}, step_output_bytes=24)
    work.validate(window)
    return dict(id='a'*32, reference='recipes/flow', commit='b'*40, scratch=False,
                memory_report=None, continuation=None, state='succeeded', seconds=22,
                work_report=dict(status='measured', device='cpu', window=window,
                                 outside_ns=4_000_000_000, output_bytes=244, units_per_second=60/18))


def forecast(row, intervals, **kwargs):
    with patch.object(work_budget, '_observation', return_value=row):
        return work_budget.budget(None, ['aaaa'], checkpoint_every=intervals, **kwargs)


class Intervals(unittest.TestCase):
    def test_failure_before_each_save_and_before_final_publication(self):
        for keep in (2, None):
            row = pilot(keep)
            for total in range(3, 35):
                result = forecast(row, [3, 5, 8], units=(total-2)*5-1)
                choices = result['checkpoint_intervals']
                self.assertEqual([p['every'] for p in choices], [5, 3, 8])
                original = result['runs'][0]
                self.assertEqual(choices[0]['target_seconds'], original['target_seconds'])
                self.assertEqual(choices[0]['output_bytes'], original['schedule']['target_output_bytes'])
                for p in choices:
                    saved, gaps = [], []
                    for step in range(1, total+1):
                        gaps.append(step - (saved[-1] if saved else 0))
                        if step < total and step % p['every'] == 0:
                            saved.append(step)
                    retained = len(saved) if keep is None else min(keep, len(saved))
                    self.assertEqual(p['saves'], len(saved))
                    self.assertEqual(p['max_replay_steps'], max(gaps))
                    self.assertEqual(p['last_save_step'], saved[-1] if saved else None)
                    self.assertEqual(p['retained'], retained)
                    self.assertEqual(p['saving_seconds'], 3*len(saved))
                    self.assertEqual(p['target_seconds'], 4+total-2+3*len(saved))
                    self.assertEqual(p['output_bytes'], 20+2*(total-2)+100*retained)
                    self.assertEqual(p['with_rotation_bytes'], p['output_bytes']+100*(len(saved)>retained))
            self.assertEqual(row, pilot(keep))

    def test_missing_sizes_and_large_counts(self):
        row = pilot()
        row['work_report']['window']['phases']['checkpoint']['retained_bytes'] = None
        choice = forecast(row, [4], units=60)['checkpoint_intervals'][1]
        self.assertIsNone(choice['with_rotation_bytes'])
        self.assertIsNone(choice['output_bytes'])
        self.assertEqual(choice['target_seconds'], 25)
        result = forecast(pilot(), [3], units=work.MAX_INT-1)
        self.assertEqual(result['checkpoint_intervals'][1]['saves'], ((work.MAX_INT-1)//5+1)//3)

    def test_refuse_unmeasured_or_inapplicable_schedules(self):
        for option in ([], True, [True], [2], [1], ['4'], [work.MAX_INT+1], list(range(3,20))):
            with self.assertRaises(ProjectError):
                forecast(pilot(), option, units=60)
        for args in ({}, dict(units=60, actual='bbbb'), dict(flops=1000), dict(units=60, repeats=True)):
            with self.assertRaises(ProjectError):
                forecast(pilot(), [4], **args)
        row = pilot()
        with self.assertRaises(ProjectError):
            forecast(dict(row, continuation={'step': 5}), [4], units=60)
        for change in (dict(offset=0), dict(every=20, count=0, elapsed_ns=0, retained_bytes=None),
                       dict(skip_last=False)):
            row = pilot()
            row['work_report']['window']['phases']['checkpoint'].update(change)
            with self.assertRaises(ProjectError):
                forecast(row, [4], units=60)
