"""Training arithmetic, measurement boundaries and matching controls. CPU only."""
from copy import deepcopy
from importlib import metadata
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

from tuldok_log import TrainingCost, WorkMeter, work
from tuldok_project import work_budget as budget
from tuldok_project.errors import ProjectError


class Accounting(unittest.TestCase):
    def test_strict_declared_cost_and_stable_serialization(self):
        for flops in [0, False, 0.5, '10', 10**40]:
            with self.subTest(flops=flops), self.assertRaises(ValueError):
                TrainingCost('dense', 'tiny', flops, 0)
        for args in [('', 'tiny', 1, 0), ('dense', 'a/b', 1, 0), ('dense', 'tiny', 1, False),
                     ('dense', 'tiny', 1, -1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                TrainingCost(*args)
        with self.assertRaises(TypeError):
            WorkMeter('tiny', 'tokens', training=True)
        with self.assertRaises(ValueError):
            TrainingCost('dense', 'tiny', 10**39, 2).report(10)
        with self.assertRaises(ValueError):
            TrainingCost('dense', 'tiny', 1, work.MAX_INT).report(1)
        for steps in (False, 0, -1, 1.5):
            with self.assertRaises(ValueError):
                TrainingCost('dense', 'tiny', 1, 2).report(steps)
        meter = WorkMeter('tiny', 'tokens', training=TrainingCost('dense', 'tiny', 10**30 + 1, 2))
        with meter.step() as step:
            step.compute(4)
        report = meter.summary()
        self.assertEqual(report['training']['total_flops'], str(3 * (10**30 + 1)))
        work.validate(json.loads(json.dumps(report)))
        for change in [dict(total_flops=3 * (10**30 + 1)), dict(total_flops='1'), dict(flops_per_step='05'),
                       dict(warmup_steps=1), dict(variant=None), dict(convention=['dense']),
                       dict(flops_per_step='1e20'), dict(flops_per_step=1), dict(extra=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                work.validate(dict(report, training={**report['training'], **change}))
        for change in [dict(format=work.FORMAT), dict(training=None), dict(phases={}), dict(training=[])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                work.validate(dict(report, **change))
        with self.assertRaisesRegex(ValueError, 'constant units'), meter.step() as step:
            step.compute(3)

    def test_largest_common_cost_against_direct_enumeration(self):
        for first in range(1, 10):
            for second in range(1, 10):
                arms = [dict(flops_per_step=str(first), warmup_steps=2),
                        dict(flops_per_step=str(second), warmup_steps=1)]
                for limit in [1, 6, 13, 41, 97]:
                    allowed = set(range(3 * first, limit + 1, first)) & set(range(2 * second, limit + 1, second))
                    if not allowed:
                        with self.assertRaises(ProjectError):
                            budget._common_cost(arms, limit)
                    else:
                        self.assertEqual(budget._common_cost(arms, limit), max(allowed))
        with self.assertRaises(ProjectError):
            budget._common_cost([dict(flops_per_step=str(10**35 + i), warmup_steps=0) for i in [0, 1]],
                                work.MAX_FLOPS)

    def test_decoder_proxy_matches_pytorch_forward_and_backward_matrix_counts(self):
        try:
            version = metadata.version('torch')
        except metadata.PackageNotFoundError:
            self.skipTest('Requires CPU-only PyTorch.')
        if not version.endswith('+cpu'):
            self.skipTest('Use a CPU-only build of PyTorch.')
        import torch
        from torch.nn.attention import sdpa_kernel, SDPBackend
        from torch.utils.flop_counter import FlopCounterMode

        example = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'examples/work-budget/fit.py'))
        for batch, length in [(8, 96), (16, 96), (8, 48)]:
            model = example['Decoder']()
            optimizer = torch.optim.AdamW(model.parameters(), lr=0.003)
            tokens = torch.arange(batch * (length + 1)).reshape(batch, length + 1) % 256
            with sdpa_kernel(SDPBackend.MATH), FlopCounterMode(display=False) as counter:
                example['update'](model, optimizer, tokens, 'fp32')
            ops = counter.get_flop_counts()['Global']
            observed = sum(ops[op] for op in (torch.ops.aten.mm, torch.ops.aten.addmm, torch.ops.aten.bmm))
            self.assertEqual(example['training_cost'](batch, length).flops_per_step, observed)


def observation(run, steps, *, schedule=None):
    meter = WorkMeter('tiny', 'tokens', precision='fp32', schedule=schedule,
                      training=TrainingCost('dense', 'variant1', 10, 2))
    for _ in range(steps):
        with meter.step() as step:
            step.compute(8)
        for name in schedule or {}:
            if meter.due(name):
                with meter.phase(name) as phase:
                    phase.retain(0)
    w = meter.summary()
    report = dict(status='measured', device='cpu', window=w, output_bytes=5, outside_ns=0,
                  units_per_second=w['units'] * 1e9 / w['elapsed_ns'])
    return dict(id=run, state='succeeded', scratch=True, commit='', reference='steps/' + run, seconds=w['elapsed_ns']/1e9,
                environment={'name': 'cpu'}, inputs={}, mask='', continuation=None,
                work_report=report, memory_report=None)


class Comparisons(unittest.TestCase):
    def setUp(self):
        self.rows = {'pilot': observation('pilot', 2), 'actual': observation('actual', 5)}
        reader = patch.object(budget, '_observation', side_effect=lambda project, key, **kw: self.rows[key])
        reader.start()
        self.addCleanup(reader.stop)

    def test_scheduled_match_against_independent_enumeration(self):
        def candidate(key, price, warmup, skip, overhead, disk):
            row = observation(key, 8)
            report = row['work_report']
            w = report['window']

            def costs(steps):
                writes = sum((i + warmup) % 3 == 0 for i in range(1, steps + 1)
                             if not skip or i < steps)
                # Retain one save, plus an incoming replacement during later writes.
                return overhead+steps+2*writes, 9+3*steps+7*min(2, writes), writes

            seconds, _, writes = costs(8)
            phase = dict(every=3, offset=warmup, skip_last=skip, count=writes, keep_last=1,
                         elapsed_ns=2*writes*budget.NS, retained_bytes=7)
            w.update(format=work.GROWING, phases={'save': phase}, step_output_bytes=24,
                     elapsed_ns=(seconds-overhead)*budget.NS, compute_ns=8*budget.NS, data_wait_ns=0,
                     training=TrainingCost('dense', key, price, warmup).report(8))
            work.validate(w)
            report.update(output_bytes=40, outside_ns=overhead*budget.NS)
            row.update(resources=dict(disk_gb=(disk+0.5)/1e9), seconds=seconds)
            self.rows[key] = row
            return {(n+warmup)*price: costs(n) for n in range(1, 121) if (n+warmup)*price <= 120}

        for price in (3, 4, 7):
            for offset in (0, 1, 2):
                for skip in (False, True):
                    for disk in (15, 24, 32, 40, 100):
                        a = candidate('pilot', price, offset, skip, 1, disk)
                        b = candidate('actual', 6, 1, not skip, 0, disk)
                        for seconds in (2, 5, 8, 11, 14, 20, 60):
                            allowed = [n for n in a.keys() & b.keys()
                                       if all(t <= seconds and size <= disk for t, size, _ in (a[n], b[n]))]
                            cap = budget.budget(None, ['pilot', 'actual'], flops=120,
                                                hours=seconds/3600)['matched_capacity']
                            self.assertEqual(cap['flops'], str(max(allowed)) if allowed else None,
                                             (price, offset, skip, disk, seconds, cap))
                            self.assertEqual(cap['status'], 'estimated' if allowed else 'insufficient')

    def test_matching_respects_whole_updates_and_each_launch_deadline(self):
        for name, price, warmup in [('pilot', 10, 2), ('actual', 15, 1)]:
            row = self.rows[name]
            w = row['work_report']['window']
            w.update(elapsed_ns=w['steps']*budget.NS, compute_ns=w['steps']*budget.NS,
                     training=TrainingCost('dense', name, price, warmup).report(w['steps']))
        self.rows['actual']['resources'] = dict(wall_hours=7/3600, checkpoint_before_timeout_seconds=3)
        result = budget.budget(None, ['pilot', 'actual'], flops=127, hours=9/3600)
        self.assertEqual(result['target_flops'], '120')
        cap = result['matched_capacity']
        self.assertEqual((cap['status'], cap['flops'], cap['minimum_flops']), ('estimated', '60', '30'))
        self.assertEqual(cap['unchecked_disk'], ['pilot', 'actual'])
        self.assertEqual([(r['run'], r['limit'], r['max_steps'], r['planned_steps'], r['planned_units'])
                          for r in cap['runs']], [('pilot', 'hours', 9, 4, 32), ('actual', 'checkpoint', 4, 3, 24)])
        self.rows['actual']['resources'] = dict(wall_hours=1/3600)
        exact = budget.budget(None, ['pilot', 'actual'], flops=120)['matched_capacity']
        self.assertEqual(exact['flops'], '30')
        self.rows['actual']['work_report']['outside_ns'] = 1
        failed = budget.budget(None, ['pilot', 'actual'], flops=120)['matched_capacity']
        self.assertEqual(failed['runs'][1]['limit'], 'wall')
        self.assertEqual((failed['status'], failed['flops']), ('insufficient', None))
        self.assertNotIn('planned_steps', failed['runs'][0])
        self.assertEqual(failed['runs'][1]['minimum_steps'], 1)
        self.assertEqual(failed['runs'][1]['minimum_seconds'], 1.000000001)
        self.assertIsNone(failed['runs'][1]['minimum_output_bytes'])

    def test_unmeasured_checkpoint_cannot_support_a_matched_recommendation(self):
        self.rows['pilot'] = observation('pilot', 2, schedule={'checkpoint': 4})
        result = budget.budget(None, ['pilot'], flops=100)
        self.assertEqual(result['target_flops'], '100')
        cap = result['matched_capacity']
        self.assertEqual((cap['status'], cap['flops']), ('unknown', None))
        self.assertIsNone(cap['runs'][0]['max_steps'])
        self.assertEqual(cap['runs'][0]['limit'], 'unmeasured')

    def test_matching_preserves_rotation_and_verifies_only_the_chosen_ceiling(self):
        for key in ('pilot', 'actual'):
            self.rows[key] = observation(key, 3, schedule={'save': 2})
            self.rows[key]['work_report']['window']['format'] = work.PERIODIC
            p = self.rows[key]['work_report']['window']['phases']['save']
            p.update(retained_bytes=5, keep_last=1, offset=0, skip_last=False)
            work.validate(self.rows[key]['work_report']['window'])
            self.rows[key]['resources'] = dict(disk_gb=9e-9)
        result = budget.budget(None, ['pilot'], flops=100)
        cap = result['matched_capacity']
        self.assertEqual((cap['status'], cap['flops'], cap['unchecked_disk']), ('estimated', '50', []))
        self.assertEqual(cap['runs'][0]['limit'], 'disk')
        self.assertEqual(cap['runs'][0]['max_steps'], 3)
        self.assertEqual(result['runs'][0]['planned_steps'], 8)
        self.rows['other'] = observation('other', 3)
        self.rows['other']['work_report']['window']['training'] = TrainingCost('dense', 'other', 20, 2).report(3)
        failed = budget.budget(None, ['pilot', 'other'], flops=100)['matched_capacity']
        self.assertEqual(failed['status'], 'insufficient')
        self.assertEqual(failed['runs'][0]['minimum_steps'], 4)
        self.assertEqual(failed['runs'][0]['minimum_output_bytes'], 10)
        self.rows['pilot']['resources'] = dict(disk_gb=4e-9)
        failed = budget.budget(None, ['pilot'], flops=100)['matched_capacity']
        self.assertEqual(failed['status'], 'estimated')  # one timed update still fits before the first save
        self.assertEqual(failed['flops'], '30')
        with self.assertRaisesRegex(ProjectError, 'Expected 100'):
            budget.budget(None, ['pilot'], flops=100, verify=['actual'])

    def test_forecast_checks_data_and_math_threads_without_disclosing_values(self):
        actual = self.rows['actual']
        for key in ('inputs', 'omp_threads', 'mkl_threads', 'openblas_threads'):
            self.rows['actual'] = dict(actual, **{key: 'private-value'})
            with self.subTest(key=key):
                for options in (dict(actual='actual'), dict(flops=70, verify=['actual'])):
                    with self.assertRaises(ProjectError) as refused:
                        budget.budget(None, ['pilot'], **options)
                    self.assertNotIn('private-value', str(refused.exception))
                compared = budget.budget(None, ['pilot', 'actual'])
                self.assertEqual(compared['differences'], ['input runs' if key == 'inputs' else 'thread limits'])
                self.assertNotIn('private-value', str(compared))

    def test_conflicting_targets_unknown_costs_and_count_limits(self):
        for options in [dict(flops=True), dict(flops=1.5), dict(flops='10'), dict(flops=10**40),
                        dict(flops=0), dict(flops=70, units=40), dict(flops=70, actual='actual'),
                        dict(flops=70, verify='actual'), dict(verify=['actual']), dict(flops=10**23)]:
            with self.subTest(options=options), self.assertRaises(ProjectError):
                budget.budget(None, ['pilot'], **options)
        w = self.rows['pilot']['work_report']['window']
        del w['training']
        w['format'] = work.FORMAT
        with self.assertRaisesRegex(ProjectError, 'TrainingCost'):
            budget.budget(None, ['pilot'], flops=100)
        with self.assertRaisesRegex(ProjectError, 'training cost'):
            budget.budget(None, ['pilot'], actual='actual')

    def test_rounding_non_scheduled_steps_and_counting_scheduled_validation(self):
        result = budget.budget(None, ['pilot'], units=9)
        self.assertEqual(result['runs'][0]['planned_units'], 16)
        self.assertEqual(result['runs'][0]['budget_units'] % 8, 0)
        with self.assertRaises(ProjectError):
            budget.budget(None, ['pilot'], units=work.MAX_INT)
        for key, steps in [('pilot', 2), ('actual', 5)]:
            self.rows[key] = observation(key, steps, schedule={'validation': 2})
        result = budget.budget(None, ['pilot'], flops=79, verify=['actual'])
        self.assertEqual(result['target_flops'], '70')
        self.assertEqual(result['runs'][0]['schedule']['counts']['validation']['target'], 2)
        self.assertEqual(result['runs'][0]['total_steps'], 7)
        self.assertEqual(result['verified'][0]['scheduled_output_error_bytes'], 0)

    def test_repeat_range_keeps_outliers_and_reports_deadline_disagreement(self):
        predictions = [dict(target_seconds=t, target_fits=t <= 5) for t in (12, 1, 4, 2)]
        result = budget.repeat_summary(predictions)
        self.assertEqual(result, dict(min_seconds=1, median_seconds=3, max_seconds=12, within_time=3))
        self.assertEqual(budget.repeat_summary(predictions[:3])['median_seconds'], 4)
        for count in (1, 2):
            with self.assertRaises(ProjectError):
                budget.repeat_summary(predictions[:count])
        with self.assertRaisesRegex(ProjectError, 'phase'):
            budget.repeat_summary(predictions + [dict(target_seconds=None, target_fits=None)])

    def test_actual_requires_the_same_phase_offset_terminal_and_retention_rules(self):
        for key, steps in [('pilot', 2), ('actual', 5)]:
            self.rows[key] = observation(key, steps, schedule={'save': 2})
        phase = self.rows['actual']['work_report']['window']['phases']['save']
        for change in (dict(offset=1), dict(skip_last=True), dict(keep_last=1)):
            with self.subTest(change=change), patch.dict(phase, change):
                with self.assertRaisesRegex(ProjectError, 'phase schedule'):
                    budget.budget(None, ['pilot'], actual='actual')
                with self.assertRaisesRegex(ProjectError, 'phase schedule'):
                    budget.budget(None, ['pilot'], flops=70, verify=['actual'])

    def test_signed_parts_scale_by_units_without_assuming_equal_work_per_step(self):
        for key, units, seconds, compute, wait in [('pilot', 10, 4, 2, 1), ('actual', 15, 6, 4, 1)]:
            row = self.rows[key]
            row['seconds'] = seconds
            w = row['work_report']['window']
            del w['training']
            w.update(format=work.FORMAT, units=units, elapsed_ns=seconds*budget.NS,
                     compute_ns=compute*budget.NS, data_wait_ns=wait*budget.NS)
            work.validate(w)
        actual = budget.budget(None, ['pilot'], actual='actual')['actual']
        self.assertEqual(actual['window_error_seconds'], 0)
        parts = actual['window_breakdown']
        self.assertEqual([p['component'] for p in parts], ['data_wait', 'compute', 'other'])
        self.assertEqual([p['error_seconds'] for p in parts], [0.5, -1., 0.5])
        self.assertEqual([p['estimated_seconds'] for p in parts], [1.5, 3., 1.5])
        self.assertEqual([p['observed_seconds'] for p in parts], [1., 4., 1.])

    def test_override_phase_name_and_skipped_terminal_do_not_change_compute(self):
        for key, steps, count in [('pilot', 5, 2), ('actual', 4, 1)]:
            row = observation(key, steps, schedule={'compute': 2})
            self.rows[key] = row
            w = row['work_report']['window']
            w['phases']['compute'].update(count=count, offset=0, keep_last=None, skip_last=True,
                                          elapsed_ns=(6 if key == 'pilot' else 1)*budget.NS)
            w.update(format=work.PERIODIC, data_wait_ns=0, compute_ns=steps*budget.NS,
                     elapsed_ns=steps*budget.NS+w['phases']['compute']['elapsed_ns'])
            work.validate(w)
            row['seconds'] = w['elapsed_ns']/budget.NS
        checked = budget.budget(None, ['pilot'], flops=60, verify=['actual'])['verified'][0]
        data, compute, other, phase = checked['window_breakdown']
        self.assertEqual(phase, dict(component='phase', phase='compute', estimated_seconds=3.,
                                     observed_seconds=1., error_seconds=2.))
        self.assertEqual([r['error_seconds'] for r in (data, compute, other)], [0., 0., 0.])
        self.assertEqual(checked['window_error_seconds'], phase['error_seconds'])

    def test_timing_components_average_tied_median_pilots_before_other_rank(self):
        def window(seconds, compute):
            return dict(units=1, elapsed_ns=seconds*budget.NS, compute_ns=compute*budget.NS, data_wait_ns=0)

        observed = dict(seconds=10., work_report=dict(window=window(9, 3)))
        pilots = [dict(target_seconds=s, outside_seconds=1, window=window(s-1, c))
                  for s, c in [(6, 1), (6, 5), (10, 1), (16, 14)]]
        for values in (pilots, pilots[::-1]):
            result = budget._timing_errors(values, observed)
            data, compute, other = result['window_breakdown']
            self.assertEqual(compute['estimated_seconds'], 2.)
            self.assertEqual([p['error_seconds'] for p in (data, compute, other)], [0., -1., -1.])
            self.assertEqual(result['time_error_seconds'], -2.)

    def test_error_components_follow_the_median_total_and_ignore_pilot_order(self):
        actual = self.rows['actual']
        actual['seconds'] = 10
        actual['work_report']['window']['elapsed_ns'] = 8_000_000_000
        # Both 6-second pilots share the lower middle rank. Average their
        # outside costs before pairing with the 10-second upper middle rank.
        pilots = [dict(target_seconds=t, outside_seconds=o,
                       window=dict(elapsed_ns=(t-o)*budget.NS, compute_ns=budget.NS, data_wait_ns=0,
                                   units=actual['work_report']['window']['units']))
                  for t, o in [(6, 1), (6, 5), (10, 7), (16, 1)]]
        for order in (pilots, pilots[::-1]):
            errors = budget._timing_errors(order, actual)
            self.assertEqual(errors['time_error_seconds'], -2)
            self.assertEqual(errors['time_error_fraction'], -0.2)
            self.assertEqual(errors['outside_error_seconds'], 3)
            self.assertEqual(errors['window_error_seconds'], -5)
        self.assertEqual(budget._timing_errors(pilots[:3], actual)['outside_error_seconds'], 1)
        actual['seconds'] = 0
        actual['work_report']['window']['elapsed_ns'] = 300_000
        rounded = budget._timing_errors(pilots[:1], actual)
        self.assertIsNone(rounded['time_error_fraction'])
        self.assertAlmostEqual(rounded['outside_error_seconds'], 1.0003)
        self.assertAlmostEqual(rounded['window_error_seconds'], 4.9997)

    def test_matching_totals_alone_cannot_pass_verification(self):
        actual = deepcopy(self.rows['actual'])
        for change in [dict(environment=None), dict(mask='0'), dict(continuation={'parent': 'old'}),
                       dict(inputs={'train': 'other'})]:
            self.rows['actual'] = {**actual, **change}
            with self.subTest(change=change), self.assertRaises(ProjectError):
                budget.budget(None, ['pilot'], flops=70, verify=['actual'])
            if 'inputs' not in change:
                with self.assertRaises(ProjectError):
                    budget.budget(None, ['pilot', 'actual'], flops=70)
        for change in [dict(precision='fp16'), dict(timing='synchronized'), dict(batch_size=99),
                       dict(units=45), dict(training=TrainingCost('dense', 'other', 10, 2).report(5)),
                       dict(training=TrainingCost('other', 'variant1', 10, 2).report(5)),
                       dict(training=TrainingCost('dense', 'variant1', 7, 5).report(5))]:
            self.rows['actual'] = deepcopy(actual)
            self.rows['actual']['work_report']['window'].update(change)
            with self.subTest(change=change), self.assertRaises(ProjectError):
                budget.budget(None, ['pilot'], flops=70, verify=['actual'])
        self.rows['actual'] = observation('actual', 5, schedule={'check': 1})
        with self.assertRaises(ProjectError):
            budget.budget(None, ['pilot'], flops=70, verify=['actual'])

    def test_pilots_need_a_common_convention_precision_and_environment(self):
        for field, value in [('precision', None), ('precision', 'fp16'), ('timing', 'synchronized'),
                             ('training', TrainingCost('other', 'variant1', 10, 2).report(5))]:
            row = observation('actual', 5)
            row['work_report']['window'][field] = value
            self.rows['actual'] = row
            with self.subTest(field=field), self.assertRaisesRegex(ProjectError, 'convention'):
                budget.budget(None, ['pilot', 'actual'], flops=70)
        self.rows['actual']['work_report']['window']['precision'] = None
        with self.assertRaisesRegex(ProjectError, 'precision'):
            budget.budget(None, ['actual'], flops=70)
