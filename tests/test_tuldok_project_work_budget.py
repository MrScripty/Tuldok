"""Measurements from real local commands and deterministic timing oracles. CPU only."""
from importlib import metadata
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, REPOSITORY, run
from test_tuldok_project_service import Service, agent
import tuldok_log
from tuldok_project import builds, local, store, v1, work_budget


class Meter(unittest.TestCase):
    def test_requested_stop_preserves_global_phase_and_excludes_partial_work(self):
        from tuldok_log import checkpoints, work

        def start(offset, warmup, steps):
            phase = tuldok_log.PhaseSchedule(4, offset=offset, skip_last=True, keep_last=2)
            return tuldok_log.WorkMeter('study', 'tokens', schedule={'checkpoint': phase},
                                        measured_steps=steps, training=tuldok_log.TrainingCost('dense', 'a', 3, warmup))

        meter = start(2, 2, 9)
        with meter.step() as step:
            step.compute(8)
            with self.assertRaises(ValueError):
                meter.stop_window(3)
        with self.assertRaises(ValueError):
            meter.checkpoint_window()
        with self.assertRaises(ValueError):
            meter.stop_window(4)
        prefix = meter.stop_window(3)
        self.assertEqual(prefix['stop_step'], 3)
        self.assertEqual(prefix['training']['total_flops'], '9')
        self.assertEqual(prefix['phases']['checkpoint']['count'], 0)
        with self.assertRaises(ValueError):
            work.validate(prefix)
        with tempfile.TemporaryDirectory() as root:
            def write(f):
                f.write(b'payload')

            checkpoints.publish(root, 3, write, compatibility='v1', window=prefix)
            self.assertEqual(checkpoints.inspect_checkpoint(root, 3).window, prefix)
            for step in (2, 4, 7):
                with self.assertRaises(checkpoints.CheckpointError):
                    checkpoints.publish(root, step, write, compatibility='v1', window=prefix)
            resumed = start(3, 0, 8)
            with resumed.step() as step:
                step.compute(8)
            due = resumed.checkpoint_window()
            self.assertEqual(resumed.stop_window(4), due)
            checkpoints.publish(root, 4, write, compatibility='v1', window=due)
            with resumed.phase('checkpoint') as phase:
                phase.retain_total(7)
            with self.assertRaises(ValueError):
                resumed.stop_window(4)
            with resumed.step() as step:
                step.compute(8)
            second = resumed.stop_window(5)
            self.assertEqual(second['phases']['checkpoint']['count'], 1)
            checkpoints.publish(root, 5, write, compatibility='v1', window=second)
            with self.assertRaises(ValueError):
                work.recovery_schedule(second, prefix=True, start_step=2)
            with self.assertRaises(ValueError):
                work.recovery_schedule(second, prefix=False, start_step=3)
        final = start(1, 0, 1)
        with final.step() as step:
            step.compute(8)
        with self.assertRaises(ValueError):
            final.stop_window(6)
        self.assertEqual(work.recovery_schedule(final.summary(), prefix=False, start_step=5), (4, 2))
        with self.assertRaises(ValueError):
            work.recovery_schedule(final.summary(), prefix=False, start_step=4)

    def test_step_output_is_opt_in_and_applies_only_to_whole_steps(self):
        meter = tuldok_log.WorkMeter('demo', 'images')
        for _ in range(3):
            with meter.step() as step:
                step.compute(4)
        for bad in (-1, True, 1.5, 2**53):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                meter.publish(step_output_bytes=bad)
        self.assertEqual(meter.summary()['format'], 'tuldok_work_v1')
        report = meter.publish(step_output_bytes=0)
        self.assertEqual(report['format'], 'tuldok_work_v5')
        self.assertEqual((report['step_output_bytes'], report['phases']), (0, {}))
        variable = tuldok_log.WorkMeter('demo', 'images')
        for count in (3, 5):
            with variable.step() as step:
                step.compute(count)
        with self.assertRaises(ValueError):
            variable.publish(step_output_bytes=5)

    def test_only_final_publication_includes_growing_output(self):
        meter = tuldok_log.WorkMeter('study', 'images', schedule={'checkpoint': tuldok_log.PhaseSchedule(
            3, offset=2, skip_last=True, keep_last=2)}, measured_steps=4,
            training=tuldok_log.TrainingCost('example', 'small', 99, 2))
        for _ in range(4):
            with meter.step() as step:
                step.compute(8)
            if meter.due('checkpoint'):
                prefix = meter.checkpoint_window()
                with meter.phase('checkpoint') as phase:
                    phase.retain_total(25)
        self.assertEqual(prefix['format'], 'tuldok_work_v4')
        final = meter.publish(step_output_bytes=80)
        for report, is_prefix in ((prefix, True), (final, False)):
            self.assertEqual(tuldok_log.work.recovery_schedule(report, prefix=is_prefix), (3, 2))
        with self.assertRaises(ValueError):
            tuldok_log.work.recovery_schedule(final, prefix=True)

    def test_checkpoint_prefix_times_only_completed_saves(self):
        from tuldok_log import checkpoints

        schedule = dict(checkpoint=tuldok_log.PhaseSchedule(4, offset=2, skip_last=True, keep_last=1))
        meter = tuldok_log.WorkMeter('study', 'tokens', schedule=schedule, measured_steps=9,
                                     training=tuldok_log.TrainingCost('dense', 'local', 11, 2))
        prefixes = []
        for i in range(1, 10):
            with meter.step() as step:
                step.compute(8)
                with self.assertRaises(ValueError):
                    meter.checkpoint_window()
            if not meter.due('checkpoint'):
                with self.assertRaises(ValueError):
                    meter.checkpoint_window()
                continue
            prefix = meter.checkpoint_window()
            self.assertEqual(prefix['steps'], i)
            self.assertEqual(prefix['training']['total_flops'], str((i+2)*11))
            with self.assertRaises(ValueError):
                meter.summary()
            with meter.phase('checkpoint') as phase:
                with self.assertRaises(ValueError):
                    meter.checkpoint_window()
                phase.retain_total(80+i)
            prefixes.append(prefix)
        before, after = [p['phases']['checkpoint'] for p in prefixes]
        self.assertEqual((before['count'], before['elapsed_ns'], before['retained_bytes']), (0, 0, None))
        self.assertEqual((after['count'], after['retained_bytes']), (1, 82))
        self.assertEqual(meter.summary()['phases']['checkpoint']['count'], 2)
        with tempfile.TemporaryDirectory() as root:
            item = checkpoints.publish(root, 8, lambda f: f.write(b'state'), compatibility='v1', window=prefix)
            self.assertEqual(checkpoints.inspect_checkpoint(root, 8).window, prefix)
            self.assertEqual(item.window, prefix)
            for bad_step in (4, 9, 12):
                with self.assertRaisesRegex(checkpoints.CheckpointError, 'off schedule'):
                    checkpoints.publish(root, bad_step, lambda f: None, compatibility='v1', window=prefix)
            for change in [dict(offset=1), dict(skip_last=False)]:
                damaged = dict(prefix, phases=dict(checkpoint=dict(after, **change)))
                with self.assertRaises(checkpoints.CheckpointError):
                    checkpoints.publish(root, 12, lambda f: None, compatibility='v1', window=damaged)
            # A final window ending between checkpoints is not a save receipt.
            with self.assertRaises(checkpoints.CheckpointError):
                checkpoints.publish(root, 11, lambda f: None, compatibility='v1', window=meter.summary())

    def test_prefix_rejects_unmeasured_training_and_other_schedules(self):
        phase = tuldok_log.PhaseSchedule(1, skip_last=True)
        cost = tuldok_log.TrainingCost('dense', 'base', 10, 0)
        for training, schedule in [(None, dict(checkpoint=phase)), (cost, dict(checkpoint=1)),
                                   (cost, dict(checkpoint=phase, validation=3))]:
            meter = tuldok_log.WorkMeter('study', 'tokens', training=training, schedule=schedule, measured_steps=2)
            with meter.step() as step:
                step.compute(4)
            with self.subTest(schedule=schedule), self.assertRaises(ValueError):
                meter.checkpoint_window()

    def test_rotating_phase_counts_global_updates_and_excludes_the_final_save(self):
        schedule = {'checkpoint': tuldok_log.PhaseSchedule(4, offset=2, skip_last=True, keep_last=1),
                    'validation': 5}
        with self.assertRaisesRegex(ValueError, 'measured_steps'):
            tuldok_log.WorkMeter('tiny', 'tokens', schedule=schedule)
        meter = tuldok_log.WorkMeter('tiny', 'tokens', schedule=schedule, measured_steps=10)
        saves = []
        for i in range(1, 11):
            with meter.step() as step:
                step.compute(3)
            if meter.due('checkpoint'):
                saves.append(i)
                with meter.phase('checkpoint') as phase:
                    with self.assertRaises(ValueError):
                        phase.retain(7)
                    phase.retain_total(i * 10)
            if meter.due('validation'):
                with meter.phase('validation') as phase:
                    with self.assertRaises(ValueError):
                        phase.retain_total(7)
                    phase.retain(7)
            if i == 9:
                with self.assertRaises(ValueError):
                    meter.summary()
        self.assertEqual(saves, [2, 6])
        window = meter.summary()
        self.assertEqual(window['format'], 'tuldok_work_v4')
        self.assertEqual(window['phases']['checkpoint']['retained_bytes'], 60)
        self.assertEqual(window['phases']['validation']['retained_bytes'], 14)
        with self.assertRaises(ValueError), meter.step():
            pass

    def test_schedule_fields_reject_ambiguous_counts(self):
        for change in [dict(every=True), dict(offset=4), dict(offset=-1), dict(offset=True),
                       dict(keep_last=False), dict(keep_last=0), dict(skip_last=1)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                tuldok_log.PhaseSchedule(**{'every': 4, **change})

    def test_terminal_phases_are_inside_the_window_and_snapshots_are_detached(self):
        syncs = []
        meter = tuldok_log.WorkMeter('toy', 'tokens', schedule={'check': 1, 'save': 2},
                                     synchronize=lambda: syncs.append(1))
        with patch('time.perf_counter_ns', side_effect=[1, 2, 5, 6, 7, 8, 9, 12, 15, 18, 20, 25]):
            for i in range(2):
                with meter.step() as step:
                    step.compute(5)
                self.assertTrue(meter.due('check'))
                self.assertEqual(meter.due('save'), bool(i))
                with meter.phase('check') as phase:
                    if not i:
                        phase.retain(0)
                if not i:
                    first = meter.summary()
            with meter.phase('save') as phase:
                phase.retain(100)
        report = meter.summary()
        self.assertEqual(len(syncs), 6)
        self.assertEqual(first['phases']['check']['retained_bytes'], 0)
        self.assertEqual(first['elapsed_ns'], 6)
        self.assertEqual(report['elapsed_ns'], 24)
        self.assertEqual(report['phases'], {
            'check': dict(count=2, every=1, retained_bytes=None, elapsed_ns=4),
            'save': dict(count=1, every=2, retained_bytes=100, elapsed_ns=5)})

    def test_cannot_skip_duplicate_or_nest_phases_or_change_work_per_step(self):
        for bad in ({}, {'check': False}, {'check': 0}, {'a b': 1}, {str(i): 1 for i in range(9)}, []):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                tuldok_log.WorkMeter('toy', 'tokens', schedule=bad)
        meter = tuldok_log.WorkMeter('toy', 'tokens', schedule={'check': 1})
        with self.assertRaises(ValueError), meter.phase('check'):
            pass
        with meter.step() as step:
            step.compute(1)
        with self.assertRaises(ValueError):
            meter.publish()
        with self.assertRaises(ValueError), meter.step():
            pass
        with meter.phase('check') as phase:
            with self.assertRaises(ValueError), meter.phase('check'):
                pass
            with self.assertRaises(ValueError):
                phase.retain(-1)
            phase.retain(0)
            with self.assertRaises(ValueError):
                phase.retain(0)
        with self.assertRaises(ValueError), meter.phase('check'):
            pass
        with self.assertRaisesRegex(ValueError, 'constant units'), meter.step() as step:
            step.compute(2)
        with self.assertRaises(ValueError):
            meter.summary()

    def test_failed_phase_does_not_yield_a_partial_measurement(self):
        meter = tuldok_log.WorkMeter('toy', 'tokens', schedule={'save': 1})
        with meter.step() as step:
            step.compute(1)
        with self.assertRaises(OSError), meter.phase('save'):
            raise OSError('disk full')
        with self.assertRaises(ValueError):
            meter.summary()

    def test_publishing_is_atomic_and_a_second_writer_cannot_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, 'work.json')
            with patch.dict(os.environ, {'TULDOK_WORK_REPORT': str(path)}):
                def measured(count):
                    meter = tuldok_log.WorkMeter('small', 'images')
                    with meter.step() as step:
                        step.compute(count)
                    return meter

                first = measured(4)
                report = first.publish()
                with self.assertRaises(ValueError):
                    first.publish()
                with self.assertRaises(FileExistsError):
                    measured(8).publish()
                self.assertEqual(json.loads(path.read_bytes()), report)
                self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_one_contiguous_window_excludes_warmup_and_keeps_gaps(self):
        calls = []
        meter = tuldok_log.WorkMeter('decoder', 'tokens', batch_size=2, context_length=4, precision='fp32',
                                     synchronize=lambda: calls.append('sync'))
        with patch('time.perf_counter_ns', side_effect=[20, 25, 35, 40, 43, 70]):
            for count in (8, 7):
                with meter.step() as step:
                    step.compute(count)
        self.assertEqual(meter.summary(), dict(
            format='tuldok_work_v1', workload='decoder', unit='tokens', timing='synchronized',
            batch_size=2, context_length=4, precision='fp32', steps=2, units=15,
            elapsed_ns=50, data_wait_ns=8, compute_ns=37))
        self.assertEqual(len(calls), 3)

    def test_incomplete_step_never_counts_and_cannot_be_silently_skipped(self):
        meter = tuldok_log.WorkMeter('classifier', 'images')
        with meter.step() as step:
            step.compute(4)
        with self.assertRaisesRegex(RuntimeError, 'failed batch'):
            with meter.step() as step:
                step.compute(8)
                raise RuntimeError('failed batch')
        with self.assertRaises(ValueError):
            meter.summary()

    def test_refuses_ambiguous_time_or_unit_counts(self):
        for bad in (True, 0, -1, 1.5, 10**20):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                with tuldok_log.WorkMeter('a', 'images').step() as step:
                    step.compute(bad)
        with self.assertRaises(ValueError):
            with tuldok_log.WorkMeter('a', 'images').step():
                pass
        with self.assertRaises(ValueError):
            with tuldok_log.WorkMeter('a', 'images').step() as step:
                step.compute(1)
                step.compute(1)


class Observations(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name)
        self.path = self.folder / 'work.json'
        self.window = dict(format='tuldok_work_v1', workload='sound', unit='frames',
                           precision=None, context_length=None, batch_size=5, timing='host',
                           steps=12, units=60, elapsed_ns=3_000_000_000,
                           data_wait_ns=250_000_000, compute_ns=2_500_000_000)

    def capture(self, *, gpu=False):
        return work_budget.capture(self.folder, 5, gpu, lambda: 123)

    def periodic(self, **changes):
        phase = dict(every=4, count=3, elapsed_ns=150_000_000, retained_bytes=60)
        self.window.update(format='tuldok_work_v2', phases={'save': {**phase, **changes}})
        self.path.write_text(json.dumps(self.window))
        return self.capture()

    def test_strict_handwritten_phase_reports(self):
        self.assertEqual(self.periodic()['status'], 'measured')
        for change in (dict(every=0), dict(every=True), dict(count=1), dict(elapsed_ns=250_000_001),
                       dict(retained_bytes=124), dict(retained_bytes=-1), dict(other=0), dict(elapsed_ns=0),
                       dict(count=0, every=13, elapsed_ns=0), dict(retained_bytes=True)):
            with self.subTest(change=change):
                self.assertEqual(self.periodic(**change), {'status': 'invalid'})
        self.window['units'] = 61
        self.assertEqual(self.periodic(), {'status': 'invalid'})
        self.window['units'] = 60
        for phases in (None, {}, [], {'validation': None}, {'save': {}}, {'x': ['every']}):
            self.path.write_text(json.dumps(dict(self.window, phases=phases)))
            self.assertEqual(self.capture(), {'status': 'invalid'})

    def test_growing_output_preserves_fixed_cost_and_rotates_saves(self):
        phase = dict(every=4, offset=2, skip_last=True, keep_last=2, count=3,
                     elapsed_ns=600_000_000, retained_bytes=100)
        window = dict(self.window, format='tuldok_work_v5', phases={'save': phase},
                      compute_ns=2_000_000_000, step_output_bytes=17)
        self.path.write_text(json.dumps(window))
        report = self.capture()
        self.assertEqual(report['status'], 'measured')
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=report, memory_report=None)
        for steps in range(1, 37):
            saves = len([i for i in range(1, steps) if (i + 2) % 4 == 0])
            ns = 2_000_000_000 + (steps + saves) * 200_000_000
            projected = work_budget._project(row, ns / 3.6e12, 5 * steps - 1)
            expected = 6 + (17 * steps + 11) // 12 + 50 * min(2, saves)
            self.assertEqual(projected['schedule']['target_output_bytes'], expected)
            self.assertEqual(projected['schedule']['budget_output_bytes'], expected)
            self.assertEqual(projected['target_seconds'], ns / 1e9)
        self.assertEqual(work_budget._project(row, 1/3600, 1)['schedule']['budget_output_bytes'], 6)
        for change in (dict(step_output_bytes=24), dict(step_output_bytes=False), dict(step_output_bytes=-1),
                       dict(format='tuldok_work_v4'), dict(phases=[]), dict(unexpected=2)):
            self.path.write_text(json.dumps(window | change))
            self.assertEqual(self.capture(), {'status': 'invalid'})

    def test_outside_time_is_itemized_without_changing_the_projection(self):
        self.path.write_text(json.dumps(self.window))
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=self.capture(), memory_report=None)
        original = work_budget._project(row, 8, 120)
        for total, unassigned, rounding in [(1_700_000_000, 300_000_000, 0), (2_000_500_000, 0, 500_000)]:
            sections = dict(setup=total - 50, save=50)
            payload = dict(format='tuldok_work_profile_v1', window=self.window, sections_ns=sections)
            self.path.write_text(json.dumps(payload))
            row['work_report'] = self.capture()
            expected = dict(sections_ns=sections, unassigned_ns=unassigned, rounding_ns=rounding)
            self.assertEqual(row['work_report']['overhead'], expected)
            self.assertEqual(work_budget._project(row, 8, 120), dict(original, overhead=expected))
        for bad in [None, [], {}, {'bad key': 3}, {'x': True}, {'x': 1.5}, {'x': -1},
                    {str(i): 1 for i in range(9)}, {'a': 2_000_000_000, 'b': 500_001}]:
            self.path.write_text(json.dumps(dict(payload, sections_ns=bad)))
            self.assertEqual(self.capture(), {'status': 'invalid'})

    def test_outside_sections_exclude_training_even_between_steps(self):
        timer = tuldok_log.OverheadTimer()
        meter = tuldok_log.WorkMeter('sound', 'frames')
        with timer.measure('prep'):
            pass
        with meter.step() as step:
            step.compute(3)
        with timer.measure('gap'):
            with self.assertRaises(ValueError):
                meter.publish(overhead=timer)
        with meter.step() as step:
            step.compute(3)
        with self.assertRaisesRegex(ValueError, 'overlap'):
            meter.publish(overhead=timer)
        with self.assertRaises(ValueError):
            with timer.measure('prep'):
                pass
        broken = tuldok_log.OverheadTimer()
        with self.assertRaises(RuntimeError):
            with broken.measure('save'):
                raise RuntimeError()
        with self.assertRaises(ValueError):
            meter.publish(overhead=broken)

    def test_outside_sections_surround_a_growing_window(self):
        timer = tuldok_log.OverheadTimer()
        meter = tuldok_log.WorkMeter('sound', 'frames')
        syncs = []
        with patch('tuldok_log.work.time.perf_counter_ns', side_effect=[1, 21, 22, 23, 26, 30, 33]):
            with timer.measure('load'):
                with self.assertRaises(ValueError):
                    with timer.measure('nested'):
                        pass
            with meter.step() as step:
                step.compute(3)
            with timer.measure('save', synchronize=lambda: syncs.append(True)):
                pass
        with patch.dict(os.environ, TULDOK_WORK_REPORT=str(self.path)):
            profile = meter.publish(overhead=timer, step_output_bytes=0)
        self.assertEqual(json.loads(self.path.read_text()), profile)
        self.assertEqual(syncs, [True, True])
        captured = self.capture()
        self.assertEqual(captured['window']['format'], 'tuldok_work_v5')
        self.assertEqual(captured['overhead']['sections_ns'], dict(load=20, save=3))
        self.assertEqual(captured['overhead']['unassigned_ns'], 5_000_000_000 - 4 - 23)

    def test_step_output_without_phases_is_bounded(self):
        window = dict(self.window, format='tuldok_work_v5', phases={}, step_output_bytes=120)
        self.path.write_text(json.dumps(window))
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=self.capture(), memory_report=None)
        self.assertEqual(work_budget._project(row, 1, 6)['schedule']['target_output_bytes'], 23)
        self.assertIsNone(work_budget._project(row, 1, 2**53 - 2)['schedule']['target_output_bytes'])

    def test_rotating_cost_matches_enumerated_saves_and_retained_files(self):
        phase = dict(every=4, offset=2, skip_last=True, keep_last=2, count=3,
                     elapsed_ns=600_000_000, retained_bytes=100)
        window = dict(self.window, format='tuldok_work_v4', phases={'save': phase},
                      elapsed_ns=3_000_000_000, compute_ns=2_000_000_000)
        self.path.write_text(json.dumps(window))
        report = self.capture()
        self.assertEqual(report['status'], 'measured')
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=report, memory_report=None)
        for steps in range(1, 37):
            saves = len([i for i in range(1, steps) if (i + 2) % 4 == 0])
            ns = 2_000_000_000 + (steps + saves) * 200_000_000
            projected = work_budget._project(row, ns / 3.6e12, 5 * steps - 1)
            self.assertEqual(projected['budget_units'], steps * 5)
            self.assertEqual(projected['target_seconds'], ns / 1e9)
            scheduled = projected['schedule']
            self.assertEqual(scheduled['counts']['save']['target'], saves)
            self.assertEqual(scheduled['counts']['save']['target_kept'], min(2, saves))
            self.assertEqual(scheduled['target_output_bytes'], 23 + 50 * min(2, saves))
            self.assertEqual(scheduled['budget_output_bytes'], scheduled['target_output_bytes'])
            extra = 50 if saves > 2 else 0
            reserve = dict(phase='save' if extra else None, extra_bytes=extra,
                           output_bytes=scheduled['target_output_bytes'] + extra)
            self.assertEqual(scheduled['target_rotation'], reserve)
            self.assertEqual(scheduled['budget_rotation'], reserve)
            self.assertEqual(work_budget._capacity(window, 2_000_000_000, (ns - 1) / 3.6e12), (steps - 1) * 5)
        for change in [dict(keep_last=0), dict(skip_last=0), dict(offset=4), dict(count=2), dict(extra=True)]:
            self.path.write_text(json.dumps(dict(window, phases={'save': dict(phase, **change)})))
            self.assertEqual(self.capture()['status'], 'invalid')
        self.path.write_text(json.dumps(dict(window, phases={'save': dict(phase, retained_bytes=None)})))
        row['work_report'] = self.capture()
        self.assertIsNone(work_budget._project(row, 1, 125)['schedule']['target_output_bytes'])
        self.assertIsNone(work_budget._project(row, 1, 125)['schedule']['target_rotation'])
        self.assertIsNone(work_budget._project(row, 1, 125)['pilot_limits']['rotation_exceeds_disk'])

    def test_one_spare_item_for_the_largest_serial_replacement(self):
        phase = dict(every=4, offset=0, skip_last=False, keep_last=2, count=3,
                     elapsed_ns=50_000_000, retained_bytes=51)
        phases = dict(save=phase, preview=dict(phase, every=3, count=4, keep_last=1, retained_bytes=21))
        window = dict(self.window, format='tuldok_work_v4', phases=phases)
        self.path.write_text(json.dumps(window))
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=self.capture(), memory_report=None, resources=dict(disk_gb=148e-9))
        def project(units):
            return work_budget._project(row, 1, units)

        # At step eight, only preview replaces a live file. The third save is due at step twelve.
        at_eight = project(40)
        self.assertEqual(at_eight['schedule']['target_rotation'], dict(phase='preview', extra_bytes=21, output_bytes=144))
        self.assertFalse(at_eight['pilot_limits']['rotation_exceeds_disk'])
        self.assertEqual(at_eight['schedule']['capacity'], dict(steps=11, units=55, output_bytes=144, limit='disk'))
        for units in (56, None):
            result = project(units)
            key = 'target' if units else 'budget'
            self.assertEqual(result['schedule'][key + '_rotation'], dict(phase='save', extra_bytes=26, output_bytes=149))
            self.assertFalse(result['pilot_limits']['scheduled_output_exceeds_disk'])
            self.assertTrue(result['pilot_limits']['rotation_exceeds_disk'])
        row['resources']['disk_gb'] = 149e-9
        self.assertFalse(project(60)['pilot_limits']['rotation_exceeds_disk'])
        self.assertEqual(project(60)['schedule']['capacity']['limit'], 'hours')

    def test_rotation_preserves_byte_rounding_and_unavailable_limits(self):
        phase = dict(every=4, offset=0, skip_last=False, keep_last=2, count=3,
                     elapsed_ns=50_000_000, retained_bytes=51)
        window = dict(self.window, format='tuldok_work_v5', phases={'save':phase, 'other':phase},
                      step_output_bytes=1)
        self.path.write_text(json.dumps(window))
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=self.capture(), memory_report=None)
        scheduled = work_budget._project(row, 1, 65)['schedule']
        self.assertEqual(scheduled['target_output_bytes'], 124)
        self.assertEqual(scheduled['target_rotation'], dict(phase='other', extra_bytes=26, output_bytes=150))
        row['work_report']['output_bytes'] = 2**53 - 2
        large = work_budget._project(row, 1, 65)
        self.assertEqual(large['schedule']['target_output_bytes'], 2**53 - 1)
        self.assertIsNone(large['schedule']['target_rotation']['output_bytes'])
        self.assertIsNone(large['pilot_limits']['rotation_exceeds_disk'])

    def test_checkpoint_writer_needs_an_extra_payload_before_it_retires_the_prior_save(self):
        from tuldok_log import checkpoints

        writer = checkpoints.CheckpointWriter(self.folder, compatibility='rotation', keep_last=1)
        payload = b'x' * 4096
        first = writer.save(1, lambda f: f.write(payload))
        phase = dict(every=12, offset=0, skip_last=False, keep_last=1, count=1,
                     elapsed_ns=50_000_000, retained_bytes=first.size)
        window = dict(self.window, format='tuldok_work_v4', phases={'checkpoint':phase})
        self.path.write_text(json.dumps(window))
        def total():
            return sum(p.stat().st_size for p in self.folder.rglob('*') if p.is_file())

        report = work_budget.capture(self.folder, 5, False, total)
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=report, memory_report=None, resources=dict(disk_gb=6144e-9))
        projected = work_budget._project(row, 1, 120)
        self.assertFalse(projected['pilot_limits']['scheduled_output_exceeds_disk'])
        self.assertTrue(projected['pilot_limits']['rotation_exceeds_disk'])

        def second(f):
            f.write(payload)
            f.flush()
            self.assertEqual(total(), projected['schedule']['target_rotation']['output_bytes'])

        writer.save(2, second)
        self.assertLess(total(), 6144)
        self.assertEqual([c.step for c in checkpoints.discover(self.folder)], [2])

    def test_scheduled_capacities_match_naive_simulation_at_every_boundary(self):
        ns = 10**9
        self.assertEqual(work_budget._capacity(dict(units=5, elapsed_ns=9 * ns), 0, 15 / 3600), 8)
        for schedule in ({'check': (4, 4)}, {'save': (2, 3), 'check': (3, 2)}):
            phases = {name: dict(every=every, count=5 // every, elapsed_ns=5 // every * seconds * ns,
                                 retained_bytes=0) for name, (every, seconds) in schedule.items()}
            window = dict(self.window, steps=5, units=15, compute_ns=5 * ns, data_wait_ns=0, phases=phases,
                          format='tuldok_work_v2', elapsed_ns=5 * ns + sum(p['elapsed_ns'] for p in phases.values()))
            work_budget.work.validate(window)
            seconds = 0
            for step in range(1, 70):
                seconds += 1 + sum(cost for every, cost in schedule.values() if step % every == 0)
                for delta, expected in [(-1, step - 1), (0, step), (1, step)]:
                    hours = (seconds * ns + delta) / (3600 * ns)
                    self.assertEqual(work_budget._capacity(window, 0, hours), 3 * expected)
            self.assertEqual(work_budget._capacity(window, 2 * ns, 1 / 3600), 0)

    def test_capacity_combines_time_and_disk_without_changing_the_target(self):
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=self.periodic(), memory_report=None, resources=dict(wall_hours=5/3600, disk_gb=123e-9))

        def capacity(seconds=60):
            return work_budget._project(row, seconds / 3600, 600)['schedule']['capacity']

        self.assertEqual(capacity(), dict(steps=12, units=60, output_bytes=123, limit='wall'))
        self.assertEqual(capacity(4), dict(steps=8, units=40, output_bytes=103, limit='hours'))
        self.assertEqual(capacity(1), dict(steps=0, units=0, output_bytes=None, limit='hours'))
        row['resources']['disk_gb'] = 122e-9
        self.assertEqual(capacity(), dict(steps=11, units=55, output_bytes=103, limit='disk'))
        row['resources']['disk_gb'] = 62e-9
        self.assertEqual(capacity(), dict(steps=0, units=0, output_bytes=None, limit='disk'))
        row['work_report'] = self.periodic(retained_bytes=None)
        self.assertIsNone(capacity())
        row['work_report'] = self.periodic(every=100, count=0, elapsed_ns=0, retained_bytes=None)
        self.assertIsNone(capacity())

    def test_planned_checkpoint_limits_capacity_without_moving_the_deadline(self):
        row = dict(state='succeeded', id='p', scratch=False, commit='c' * 40, reference='recipes/p', seconds=5,
                   work_report=self.periodic(), memory_report=None,
                   resources=dict(wall_hours=5/3600, checkpoint_before_timeout_seconds=1, disk_gb=123e-9))
        report = work_budget._project(row, 8, 60)
        limits = report['pilot_limits']
        self.assertEqual(limits['wall_units'], 60)
        self.assertTrue(limits['target_fits_wall'])
        self.assertEqual(limits['checkpoint_stop'], dict(seconds=4, units=40, target_fits=False))
        self.assertEqual(report['schedule']['capacity'], dict(limit='checkpoint', steps=8, units=40, output_bytes=103))
        self.assertEqual(work_budget._project(row, 4/3600, 40)['schedule']['capacity']['limit'], 'hours')
        row['resources']['disk_gb'] = 62e-9
        self.assertEqual(work_budget._project(row, 8, 60)['schedule']['capacity']['limit'], 'disk')

    def test_launcher_limits_are_separate_from_the_selected_budget(self):
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=self.periodic(), memory_report=None, resources=dict(wall_hours=5/3600, disk_gb=123e-9))
        def project(units):
            return work_budget._project(row, 8, units)

        limits = project(60)['pilot_limits']
        self.assertEqual(limits, dict(wall_seconds=5, disk_bytes=123, wall_units=60,
                                      target_fits_wall=True, scheduled_output_exceeds_disk=False))
        next_step = project(61)
        self.assertTrue(next_step['target_fits'])
        self.assertFalse(next_step['pilot_limits']['target_fits_wall'])
        self.assertFalse(next_step['pilot_limits']['scheduled_output_exceeds_disk'])
        self.assertTrue(project(76)['pilot_limits']['scheduled_output_exceeds_disk'])
        self.assertTrue(project(None)['pilot_limits']['scheduled_output_exceeds_disk'])
        self.assertIsNone(project(None)['pilot_limits']['target_fits_wall'])
        row['resources'] = dict(wall_hours=1e300, disk_gb=1e20)
        huge = project(60)['pilot_limits']
        self.assertIsNone(huge['wall_units'])
        self.assertIsNone(huge['disk_bytes'])
        self.assertFalse(huge['scheduled_output_exceeds_disk'])
        del row['resources']
        row['work_report'] = self.periodic(every=100, count=0, elapsed_ns=0, retained_bytes=None)
        unknown = project(60)['pilot_limits']
        self.assertEqual(unknown['wall_seconds'], 86400)
        for field in ('wall_units', 'target_fits_wall', 'scheduled_output_exceeds_disk'):
            self.assertIsNone(unknown[field])

    def test_partial_target_counts_complete_steps_and_scales_only_retained_bytes(self):
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=self.periodic(), memory_report=None)
        projection = work_budget._project(row, 5 / 3600, 61)
        self.assertEqual(projection['budget_units'], 60)
        self.assertFalse(projection['target_fits'])
        self.assertEqual(projection['target_seconds'], 5.2375)
        self.assertEqual(projection['schedule']['target_steps'], 13)
        self.assertEqual(projection['schedule']['target_output_bytes'], 123)
        self.assertEqual(projection['linear_output_bytes'], 134)
        projection = work_budget._project(row, 5 / 3600, 76)
        self.assertEqual(projection['schedule']['target_output_bytes'], 143)
        self.assertEqual(projection['schedule']['counts']['save'], dict(target=4, budget=3))
        row['work_report'] = self.periodic(retained_bytes=None)
        projection = work_budget._project(row, 5 / 3600, 60)
        self.assertTrue(projection['target_fits'])
        self.assertIsNone(projection['schedule']['target_output_bytes'])
        row['work_report'] = self.periodic(every=100, count=0, elapsed_ns=0, retained_bytes=None)
        projection = work_budget._project(row, 5 / 3600, 500)
        self.assertEqual(projection['schedule']['unobserved'], ['save'])
        for field in ('target_fits', 'target_seconds', 'budget_units'):
            self.assertIsNone(projection[field])

    def test_capacity_crosses_the_safe_integer_boundary_without_losing_a_target(self):
        maximum = 2**53 - 1
        self.path.write_text(json.dumps(dict(self.window, units=maximum)))
        row = dict(state='succeeded', id='p', scratch=True, commit='', reference='steps/p', seconds=5,
                   work_report=self.capture(), memory_report=None)
        # The full target takes exactly five seconds. Move the deadline by one nanosecond.
        for offset, fits in ((-1, False), (0, True), (1, True)):
            with self.subTest(offset=offset):
                hours = (5_000_000_000 + offset) / 3_600_000_000_000
                item = work_budget._project(row, hours, maximum)
                expected = (3_000_000_000 + offset) * maximum // 3_000_000_000
                self.assertEqual(item['budget_units'], expected if expected <= maximum else None)
                self.assertIs(item['target_fits'], fits)

    def test_large_capacity_preserves_deadline_checks_for_representable_targets(self):
        # Eight hours allow over 9,000 three-second windows after two seconds of startup.
        units = 12 * 10**11
        self.assertGreater(9000 * units, 2**53)
        self.window.update(units=units)
        for kind in ('plain', 'scheduled', 'costed'):
            with self.subTest(kind=kind):
                window = dict(self.window)
                if kind == 'scheduled':
                    window.update(format='tuldok_work_v2', phases={'save': dict(
                        every=4, count=3, elapsed_ns=150_000_000, retained_bytes=60)})
                if kind == 'costed':
                    window.update(format='tuldok_work_v3',
                                  training=tuldok_log.TrainingCost('dense', 'tiny', 10, 0).report(12))
                self.path.write_text(json.dumps(window))
                report = self.capture()
                self.assertIsNone(report['overnight_units'])
                predictions = []
                for run in 'abc':
                    row = dict(state='succeeded', id=run, scratch=True, commit='', reference='steps/' + run,
                               seconds=5, work_report=report, memory_report=None)
                    item = work_budget._project(row, 8, units)
                    self.assertIsNone(item['budget_units'])
                    self.assertIsNone(item['budget_linear_output_bytes'])
                    self.assertEqual(item['target_seconds'], 5)
                    self.assertIs(item['target_fits'], True)
                    self.assertIsNone(item['pilot_limits']['wall_units'])
                    self.assertIs(item['pilot_limits']['target_fits_wall'], True)
                    if kind == 'scheduled':
                        self.assertIsNone(item['schedule']['budget_steps'])
                        self.assertIsNone(item['schedule']['capacity'])
                        # The disk ceiling may still yield a representable count.
                        limited = dict(row, resources={'disk_gb': 123e-9})
                        self.assertEqual(work_budget._project(limited, 8, None)['schedule']['capacity'],
                                         dict(steps=15, units=15 * 10**11, output_bytes=123, limit='disk'))
                    predictions.append(item)
                self.assertEqual(work_budget.repeat_summary(predictions)['within_time'], 3)

    def test_occupancy_floor_and_overhead_do_not_scale_with_target(self):
        self.path.write_text(json.dumps(self.window))
        report = self.capture()
        self.assertEqual(report['units_per_second'], 20)
        self.assertEqual(report['outside_ns'], 2_000_000_000)
        self.assertEqual(report['overnight_units'], (8 * 3600 - 2) * 20)
        self.assertEqual(self.capture(gpu=True), {'status': 'unsynchronized'})
        self.path.write_text(json.dumps(dict(self.window, timing='synchronized')))
        self.assertEqual(self.capture(gpu=True)['status'], 'measured')

    def test_malformed_reports_remain_unavailable(self):
        self.assertIsNone(self.capture())
        for bad in [dict(units=True), dict(steps=61), dict(units=1.0), dict(elapsed_ns=5_000_500_001),
                    dict(data_wait_ns=-1), dict(data_wait_ns=500_000_001), dict(compute_ns=0),
                    dict(unit='wrong\nline'), dict(workload='x' * 65), dict(timing='cuda'),
                    dict(precision=['fp16']), dict(precision=''), dict(context_length=False),
                    dict(extra=123), dict(format='new')]:
            with self.subTest(bad=bad):
                self.path.write_text(json.dumps(dict(self.window, **bad)))
                self.assertEqual(self.capture(), {'status': 'invalid'})
        for data in [b'', b'\xff', b'[' * 1500, b' ' * 4097,
                     b'{"steps":1,' + json.dumps(self.window).encode()[1:]]:
            self.path.write_bytes(data)
            self.assertEqual(self.capture(), {'status': 'invalid'})
        self.path.unlink()
        os.mkfifo(self.path)
        self.assertEqual(self.capture(), {'status': 'invalid'})


@unittest.skipUnless(DATABASE, 'Use a disposable project database.')
class Trials(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.folder = self.root / 'project'
        env = patch.dict(os.environ, {local.HOME_VARIABLE: str(self.root / 'private'), 'CUDA_VISIBLE_DEVICES': ''})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.drop)
        (self.root / 'fit.py').write_text("""import os, pathlib, sys, time
from tuldok_log import WorkMeter
out = pathlib.Path(sys.argv[1])
meter = WorkMeter('small', 'tokens', batch_size=int(sys.argv[2]), context_length=4, precision='fp32')
for _ in range(int(sys.argv[3])):
    with meter.step() as step:
        time.sleep(0.002)
        step.compute(int(sys.argv[2]) * 4)
        time.sleep(0.004)
meter.publish()
out.joinpath('weights.bin').write_bytes(b'M' * 1024)
""")

    def drop(self):
        path = self.folder / 'tuldok.json'
        if path.exists():
            store.drop_project(json.loads(path.read_text())['id'])

    def test_documented_decoder_forecast_and_held_out_duration_on_cpu(self):
        try:
            version = metadata.version('torch')
        except metadata.PackageNotFoundError:
            self.skipTest('Use an environment with CPU-only PyTorch.')
        if not version.endswith('+cpu'):
            self.skipTest('Only use a CPU-only build of PyTorch for this fixture.')
        example = REPOSITORY / 'examples/work-budget'
        (self.root / 'fit.py').write_bytes((example / 'fit.py').read_bytes())
        guide = (example / 'README.md').read_text().splitlines()

        def trial(name):
            line, = [line for line in guide if line.startswith('tu trial ') and f'project {name} ' in line]
            paths = {'$CPU': sys.executable, 'PYTHONPATH=$TULDOK_ROOT': 'PYTHONPATH=' + str(REPOSITORY),
                     'project': str(self.folder)}
            command = [paths.get(word, word) for word in shlex.split(line)[1:]]
            done = run(*command, stdin='y\n')
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            with store.open_project(self.folder) as project:
                return builds.runs(project, f'steps/{name}')[0]['id']

        pilot = trial('reference')
        forecast = v1.budget(self.folder, [pilot], units=1228800)
        estimate = forecast['runs'][0]
        limits = estimate['pilot_limits']
        self.assertEqual(limits['wall_seconds'], 60)
        self.assertLess(limits['wall_units'], estimate['budget_units'])
        self.assertEqual(limits['target_fits_wall'], estimate['target_seconds'] <= 60)
        actual = trial('longer')
        check = v1.budget(self.folder, [pilot], units=1228800, actual=actual)
        self.assertEqual(forecast['runs'], check['runs'])
        self.assertEqual(check['runs'][0]['window']['units'], 122880)
        for observation in (estimate, check['actual']):
            profile = observation['overhead']
            self.assertEqual(set(profile['sections_ns']), {'imports', 'setup', 'warmup', 'save'})
            self.assertEqual(sum(profile['sections_ns'].values()) + profile['unassigned_ns'],
                             round(observation['outside_seconds'] * 1e9))
        detail = run('run', self.folder, pilot)
        self.assertIn('outside training', detail.stdout)
        display = run('budget', self.folder, pilot, '--actual', actual)
        self.assertEqual(display.stdout.count('outside training'), 2, display.stdout + display.stderr)
        self.assertEqual(display.stdout.count('unassigned'), 2)
        self.assertGreater(check['actual']['seconds'], 0)
        self.assertEqual(check['actual']['fixed_output_error_bytes'], 0)
        served = Service(self.folder)
        self.addCleanup(served.close)
        checked = served.call('training_budget', dict(runs=[pilot], actual=actual), agent('inspect'))
        self.assertEqual(checked['forecast'], check)

        periodic = trial('periodic')
        expected = v1.budget(self.folder, [periodic], units=652800)
        extended = trial('extended')
        result = v1.budget(self.folder, [periodic], units=652800, actual=extended)
        self.assertEqual(result['runs'], expected['runs'])
        counts = result['runs'][0]['schedule']['counts']
        self.assertEqual({name: p['target'] for name, p in counts.items()}, {'validation': 21, 'snapshot': 8})
        self.assertEqual(result['actual']['scheduled_output_error_bytes'], 0)

    def test_compute_example_saves_prospective_plan_and_checks_variants(self):
        try:
            version = metadata.version('torch')
        except metadata.PackageNotFoundError:
            self.skipTest('Requires CPU-only PyTorch.')
        if not version.endswith('+cpu'):
            self.skipTest('Use CPU-only PyTorch.')
        root = self.root / 'fresh'
        self.folder = root / 'decoder' / 'project'
        command = [sys.executable, str(REPOSITORY / 'examples/work-budget/match.py'), str(root),
                   '--cpu', sys.executable]
        env = dict(os.environ, PYTHONPATH=str(REPOSITORY))
        done = subprocess.run(command, cwd=self.root, env=env, input='y\n' * 6, text=True, capture_output=True,
                              timeout=400)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(done.stdout.count('Run these working files?'), 6)
        plan = json.loads((root / 'plan.json').read_text())
        checked = json.loads((root / 'verified.json').read_text())
        self.assertIsNone(plan['verified'])
        self.assertEqual(plan['runs'], checked['runs'])
        self.assertEqual(checked['target_flops'], '57755566080')
        for item in checked['verified']:
            self.assertAlmostEqual(sum(p['error_seconds'] for p in item['window_breakdown']),
                                   item['window_error_seconds'])
        self.assertEqual([r['window']['steps'] for r in checked['verified']], [301, 148, 715])
        self.assertEqual({r['window']['training']['total_flops'] for r in checked['verified']}, {'57755566080'})
        self.assertEqual(len({r['window']['training']['total_flops'] for r in plan['runs']}), 3)
        again = subprocess.run(command, cwd=self.root, env=env, input='', text=True, capture_output=True, timeout=10)
        self.assertNotEqual(again.returncode, 0)
        self.assertIn('new directory', again.stderr)
        self.assertEqual(json.loads((root / 'plan.json').read_text()), plan)

    def trial(self, name, batch=8, steps=5, **env):
        done = v1.trial(self.folder, name, ['python', 'fit.py', '{output}', str(batch), str(steps)],
                        outputs={'weights': 'weights.bin'}, interpreter=sys.executable, stdlib=True,
                        extra_env={'PYTHONPATH': str(REPOSITORY), **env}, confirm=lambda _: True)
        self.assertEqual(done['state'], 'succeeded', done)
        return done['run']

    def test_overnight_estimate_warns_about_the_saved_trial_cutoff(self):
        pilot = self.trial('minute')
        path = self.folder / 'steps/minute.json'
        document = json.loads(path.read_text())
        document['run']['resources']['wall_hours'] = 12
        path.write_text(json.dumps(document))
        forecast = v1.budget(self.folder, [pilot], units=1_000_000)
        item = forecast['runs'][0]
        self.assertTrue(item['target_fits'])
        limits = item['pilot_limits']
        self.assertEqual(limits['wall_seconds'], 60)
        self.assertEqual(limits['disk_bytes'], 50_000_000_000)
        self.assertLess(limits['wall_units'], 1_000_000)
        self.assertFalse(limits['target_fits_wall'])
        self.assertIsNone(limits['scheduled_output_exceeds_disk'])
        args = ('budget', self.folder, pilot, '--units', '1000000')
        self.assertEqual(json.loads(run(*args, '--json').stdout), forecast)
        shown = run(*args)
        self.assertIn('Target exceeds the pilot wall limit', shown.stdout)
        self.assertIn(f"{limits['wall_units']} tokens", shown.stdout)
        service = Service(self.folder)
        self.addCleanup(service.close)
        reply = service.call('training_budget', dict(runs=[pilot], units=1_000_000), agent('inspect'))
        self.assertEqual(reply['forecast'], forecast)
        self.assertEqual(reply['candidates'], [])

    def test_cli_and_service_flag_thread_changes_and_refuse_them_as_actuals(self):
        pilot = self.trial('pilot', OMP_NUM_THREADS='1')
        altered = self.trial('altered', OMP_NUM_THREADS='2')
        service = Service(self.folder)
        self.addCleanup(service.close)
        reply = service.call('training_budget', dict(runs=[pilot, altered]), agent('inspect'))
        self.assertEqual(reply['forecast']['differences'], ['thread limits'])
        self.assertNotIn('OMP_NUM_THREADS', json.dumps(reply))
        text = run('budget', self.folder, pilot, altered)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('thread limits', text.stdout)
        checked = run('budget', self.folder, pilot, '--actual', altered, '--json')
        self.assertNotEqual(checked.returncode, 0)
        self.assertFalse(checked.stdout)
        with self.assertRaisesRegex(store.ProjectError, 'thread limits'):
            service.call('training_budget', dict(runs=[pilot], actual=altered), agent('inspect'))

    def test_repeated_recipes_allow_one_verified_step_setting(self):
        self.trial('initialize')
        (self.root / 'configured.py').write_text("""import json, pathlib, sys
from tuldok_log import WorkMeter
settings = json.loads(pathlib.Path(sys.argv[1]).read_bytes())
meter = WorkMeter('configured', 'tokens')
for _ in range(int(settings['steps'])):
    with meter.step() as step:
        step.compute(4)
meter.publish()
(pathlib.Path(sys.argv[2]) / 'weights.bin').write_bytes(b'done')
""")
        template = json.loads((self.folder / 'steps/initialize.json').read_text())['run']
        names = ['first', 'second', 'third', 'long', 'rate', 'boolean', 'command', 'wrong']
        for name in names:
            settings = dict(steps=3 if name in names[:3] else 8, rate=1, seed=17)
            if name == 'rate':
                settings['rate'] = 2
            if name == 'boolean':
                settings['rate'] = True
            if name == 'wrong':
                settings['steps'] = 8.0
            argv = ['python', 'configured.py', '{settings}', '{output}']
            if name == 'command':
                argv.append('--other')
            job = dict(template, command=argv, settings=settings, sources=['configured.py'],
                       env={'PYTHONPATH': str(REPOSITORY)})
            doc = dict(format='tuldok_definition_v1', kind='recipe', title=name, run=job)
            path = self.folder / 'recipes' / (name + '.json')
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(doc))
        built = run('build', self.folder, *['recipes/' + n for n in names], '--scratch', '--yes')
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        with store.open_project(self.folder) as project:
            ids = [builds.runs(project, 'recipes/' + n)[0]['id'] for n in names]
        pilots, actual = ids[:3], ids[3]
        with self.assertRaisesRegex(store.ProjectError, 'settings'):
            v1.budget(self.folder, pilots, actual=actual, repeats=True)
        options = dict(repeats=True, step_setting='steps')
        forecast = v1.budget(self.folder, pilots, units=32, **options)
        checked = v1.budget(self.folder, pilots, actual=actual, **options)
        self.assertEqual(forecast, dict(checked, actual=None))
        self.assertEqual(checked['repeats']['step_setting'], 'steps')
        self.assertEqual(checked['actual']['run'], actual)
        args = ('budget', self.folder, *pilots, '--actual', actual, '--repeats', '--step-setting', 'steps')
        self.assertEqual(json.loads(run(*args, '--json').stdout), checked)
        self.assertNotEqual(run(*args, '--step-setting', 'seed').returncode, 0)
        service = Service(self.folder)
        self.addCleanup(service.close)
        reply = service.call('training_budget', dict(runs=pilots, actual=actual, **options), agent('inspect'))
        self.assertEqual(reply['forecast'], forecast | {'actual': checked['actual']})
        for bad in ids[4:]:
            with self.subTest(run=bad), self.assertRaises(store.ProjectError):
                v1.budget(self.folder, pilots, actual=bad, **options)
        for name in ('seed', 'missing', '', ['steps']):
            with self.subTest(setting=name), self.assertRaises(store.ProjectError):
                v1.budget(self.folder, pilots, units=32, repeats=True, step_setting=name)
        with self.assertRaises(store.ProjectError):
            v1.budget(self.folder, pilots, units=32, step_setting='steps')

    def test_repeat_forecast_keeps_each_pilot_and_checks_a_separate_run(self):
        pilots = [self.trial('pilot-' + str(i)) for i in range(3)]
        first = v1.budget(self.folder, pilots, units=320, repeats=True)
        times = sorted(row['target_seconds'] for row in first['runs'])
        self.assertEqual(first['repeats'], dict(min_seconds=times[0], median_seconds=times[1],
                                              max_seconds=times[2], within_time=3))
        actual = self.trial('actual', steps=10)
        check = v1.budget(self.folder, pilots, repeats=True, actual=actual)
        self.assertEqual(first['runs'], check['runs'])
        self.assertEqual(first['repeats'], check['repeats'])
        self.assertEqual(check['actual']['time_error_seconds'], times[1] - check['actual']['seconds'])
        observed = check['actual']
        self.assertAlmostEqual(observed['window_error_seconds'] + observed['outside_error_seconds'],
                               observed['time_error_seconds'])
        self.assertAlmostEqual(observed['time_error_fraction'], times[1] / observed['seconds'] - 1)
        display = run('budget', self.folder, *pilots, '--actual', actual, '--repeats')
        self.assertEqual(display.returncode, 0, display.stderr)
        self.assertIn(f"{observed['time_error_fraction']:+.1%}", display.stdout)
        self.assertIn('Outside window', display.stdout)
        self.assertIn('Other inside window', display.stdout)
        self.assertAlmostEqual(sum(r['error_seconds'] for r in observed['window_breakdown']),
                               observed['window_error_seconds'])
        cli = run('budget', self.folder, *pilots, '--actual', actual, '--repeats', '--json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), check)
        service = Service(self.folder)
        self.addCleanup(service.close)
        self.assertEqual(service.call('training_budget', dict(runs=pilots, actual=actual, repeats=True),
                                      agent('inspect'))['forecast'], check)
        for args in (dict(), dict(actual=pilots[-1]), dict(flops=100), dict(units=320, repeats='yes')):
            with self.subTest(args=args), self.assertRaises(store.ProjectError):
                v1.budget(self.folder, pilots, **{'repeats': True, **args})
        changed = self.trial('more-steps', steps=6)
        with self.assertRaises(store.ProjectError):
            v1.budget(self.folder, pilots + [changed], units=320, repeats=True)
        other = v1.trial(self.folder, 'other', ['python', 'fit.py', '{output}', '8', '5', '--different-method'],
                         outputs={'weights': 'weights.bin'}, interpreter=sys.executable, stdlib=True,
                         extra_env={'PYTHONPATH': str(REPOSITORY)}, confirm=lambda _: True)['run']
        with self.assertRaisesRegex(store.ProjectError, 'command'):
            v1.budget(self.folder, pilots + [other], units=320, repeats=True)
        file = self.root / 'fit.py'
        file.write_text(file.read_text() + '\n# new source\n')
        edited = self.trial('edited')
        for kwargs in (dict(runs=pilots + [edited], units=320), dict(runs=pilots, actual=edited)):
            with self.assertRaisesRegex(store.ProjectError, 'sources'):
                v1.budget(self.folder, repeats=True, **kwargs)

    def test_served_budget_discovers_only_other_measured_runs_and_never_builds(self):
        pilot = self.trial('pilot')
        large = self.trial('wide', batch=16)
        actual = self.trial('actual', steps=10)
        file = self.root / 'fit.py'
        source = file.read_text()
        file.write_text(source.replace("'tokens'", "'images'"))
        self.trial('images')
        file.write_text(source.replace('meter.publish()', ''))
        self.trial('unmeasured')
        served = Service(self.folder)
        self.addCleanup(served.close)

        def read(runs, **options):
            return served.call('training_budget', dict(runs=runs, **options), agent('inspect'))

        with self.assertRaises(store.ProjectError) as refused:
            served.call('training_budget', dict(runs=[pilot]), agent('execute'))
        self.assertEqual(refused.exception.code, 'forbidden')
        reply = read([pilot], hours=2, units=320)
        self.assertEqual(reply['forecast'], v1.budget(self.folder, [pilot], hours=2, units=320))
        self.assertEqual([item['run'] for item in reply['candidates']], [actual, large])
        self.assertEqual(reply['candidates'][1]['batch_size'], 16)
        self.assertFalse(reply['truncated'])
        self.assertNotIn(str(REPOSITORY), json.dumps(reply))
        self.assertNotIn('PYTHONPATH', json.dumps(reply))
        self.assertEqual(read([pilot, large], hours=1)['forecast'], v1.budget(self.folder, [pilot, large], hours=1))
        self.assertEqual(read([pilot], actual=actual)['forecast'], v1.budget(self.folder, [pilot], actual=actual))
        with patch.object(work_budget, 'CANDIDATES', 1):
            limited = read([pilot])
            self.assertTrue(limited['truncated'])
            self.assertEqual(limited['candidates'], reply['candidates'][:1])
        for bad in (dict(units=True), dict(hours=0), dict(actual=large), dict(flops=100), dict(flops='1\n')):
            with self.subTest(bad=bad), self.assertRaises(store.ProjectError):
                read([pilot], **bad)
        self.assertEqual(len(served.call('runs', {}, agent('inspect'))['runs']), 5)

    def test_compare_checkpoint_intervals_without_changing_the_pilot(self):
        file = self.root / 'fit.py'
        template = file.read_text().replace('import WorkMeter', 'import PhaseSchedule, TrainingCost, WorkMeter')
        template = template.replace("precision='fp32'", """precision='fp32', measured_steps=int(sys.argv[3]),
                  training=TrainingCost('dense', 'base', 50, 1),
                  schedule={'checkpoint': PhaseSchedule(3, offset=1, skip_last=True, keep_last=1)}""")
        file.write_text(template.replace('meter.publish()', """    if meter.due('checkpoint'):
        with meter.phase('checkpoint') as phase:
            out.joinpath('latest').write_bytes(b'a' * 300)
            phase.retain_total(300)
meter.publish()"""))
        pilot = self.trial('pilot', steps=5)
        previous = v1.budget(self.folder, [pilot], units=320)
        report = v1.budget(self.folder, [pilot], units=320, checkpoint_every=[2, 12])
        args = ('budget', self.folder, pilot, '--units', '320', '--checkpoint-every', '2', '--checkpoint-every', '12')
        self.assertEqual(json.loads(run(*args, '--json').stdout), report)
        text = run(*args).stdout
        self.assertIn('max replay', text)
        self.assertIn('target under limits', text)
        self.assertEqual(text.count('no periodic save before target'), 1)
        self.assertIn('fits', text)
        self.assertEqual(report['checkpoint_intervals'][0]['capacity'], previous['runs'][0]['schedule']['capacity'])
        served = Service(self.folder)
        self.addCleanup(served.close)
        options = dict(runs=[pilot], units=320, checkpoint_every=[2, 12])
        self.assertEqual(served.call('training_budget', options, agent('inspect'))['forecast'], report)
        rows = report.pop('checkpoint_intervals')
        self.assertEqual(report, previous)
        self.assertEqual([row['max_replay_steps'] for row in rows], [3, 2, 11])
        self.assertEqual([row['saves'] for row in rows], [3, 5, 0])
        self.assertEqual(v1.budget(self.folder, [pilot], units=320), previous)

    def test_cli_distinguishes_writes_from_rotating_output(self):
        file = self.root / 'fit.py'
        template = file.read_text().replace('import WorkMeter', 'import PhaseSchedule, WorkMeter')
        template = template.replace("precision='fp32'", """precision='fp32', measured_steps=int(sys.argv[3]),
                  schedule={'save': PhaseSchedule(3, offset=1, skip_last=True, keep_last=1)}""")
        file.write_text(template.replace('meter.publish()', """    if meter.due('save'):
        with meter.phase('save') as phase:
            out.joinpath('latest').write_bytes(b'a' * 300)
            phase.retain_total(300)
meter.publish()"""))
        pilot = self.trial('pilot', steps=5)
        actual = self.trial('actual', steps=11)
        detail = run('run', self.folder, pilot)
        self.assertIn('offset 1 · skip final step · keep last 1', detail.stdout)
        shown = run('budget', self.folder, pilot, '--actual', actual)
        self.assertIn('Estimated capacity under pilot limits', shown.stdout)
        self.assertIn('3 (1 kept)', shown.stdout)
        self.assertIn('Rotation reserve for save', shown.stdout)
        self.assertIn('300 B extra', shown.stdout)
        self.assertIn('Scheduled output minus observed +0 B', shown.stdout)

    def test_append_only_trace_scales_independently_of_replaced_state(self):
        file = self.root / 'fit.py'
        template = file.read_text().replace('import WorkMeter', 'import PhaseSchedule, WorkMeter')
        template = template.replace("precision='fp32'", """precision='fp32', measured_steps=int(sys.argv[3]),
                  schedule={'save': PhaseSchedule(3, offset=1, skip_last=True, keep_last=1)}""")
        file.write_text(template.replace('meter.publish()', """    with (out/'events').open('ab') as log:
        log.write(b'x' * 120)
    if meter.due('save'):
        with meter.phase('save') as phase:
            out.joinpath('latest').write_bytes(b'a' * 300)
            phase.retain_total(300)
meter.publish(step_output_bytes=(out/'events').stat().st_size)"""))
        pilot = self.trial('pilot', steps=5)
        actual = self.trial('actual', steps=11)
        shown = run('budget', self.folder, pilot, '--actual', actual)
        self.assertIn('600 B across 5 measured steps', shown.stdout)
        self.assertIn('Scheduled output minus observed +0 B', shown.stdout)

    def test_scheduled_storage_forecast_cli_and_comparison_guards(self):
        file = self.root / 'fit.py'
        template = file.read_text().replace("precision='fp32'", "precision='fp32', schedule={'save': INTERVAL}")
        template = template.replace('meter.publish()', """    if meter.due('save'):
        with meter.phase('save') as phase:
            out.joinpath(f'snapshot-{_}').write_bytes(b'a' * 300)
            phase.retain(300)
meter.publish()""")
        file.write_text(template.replace('INTERVAL', '3'))
        short = self.trial('short', steps=2)
        pilot = self.trial('pilot', steps=5)
        prediction = v1.budget(self.folder, [pilot], units=320)
        actual = self.trial('actual', steps=10)
        result = v1.budget(self.folder, [pilot], actual=actual)
        self.assertEqual(prediction['runs'], result['runs'])
        self.assertEqual(result['runs'][0]['schedule']['target_output_bytes'], 1924)
        self.assertEqual(result['actual']['scheduled_output_error_bytes'], 0)
        detail = run('run', self.folder, pilot)
        self.assertIn('Every 3 steps', detail.stdout)
        shown = run('budget', self.folder, pilot, '--actual', actual)
        self.assertIn('Scheduled output minus observed +0 B', shown.stdout)
        show_short = run('budget', self.folder, short, '--units', '320')
        self.assertIn('Extend the pilot to measure save', show_short.stdout)
        with self.assertRaisesRegex(store.ProjectError, 'Measure each'):
            v1.budget(self.folder, [short], actual=actual)
        for name, change in [('cadence', template.replace('INTERVAL', '2')),
                             ('units', template.replace('INTERVAL', '3').replace(' * 4)', ' * 5)'))]:
            file.write_text(change)
            other = self.trial(name)
            with self.assertRaisesRegex(store.ProjectError, 'schedule'):
                v1.budget(self.folder, [pilot], actual=other)

    def test_costed_pilots_are_exact_in_cli_python_and_run_history(self):
        file = self.root / 'fit.py'
        file.write_text(file.read_text().replace('import WorkMeter', 'import TrainingCost, WorkMeter').replace(
            "precision='fp32'", """precision='fp32',
                  training=TrainingCost('matmul-v1', 'batch-' + sys.argv[2], 9007199254740993 * int(sys.argv[2]), 1)"""))
        pilots = [self.trial('one', batch=1), self.trial('three', batch=3)]
        common = 9007199254740993 * 12
        ceiling = common + 1
        forecast = v1.budget(self.folder, pilots, flops=ceiling)
        self.assertEqual(forecast['target_flops'], str(common))
        self.assertEqual(forecast['matched_capacity']['flops'], str(common))
        self.assertEqual(forecast['matched_capacity']['unchecked_disk'], pilots)
        self.assertEqual(forecast['unused_flops'], '1')
        self.assertIsNone(forecast['verified'])
        self.assertEqual([p['planned_steps'] for p in forecast['runs']], [11, 3])
        self.assertEqual([p['planned_units'] for p in forecast['runs']], [44, 36])
        with store.open_project(self.folder) as project:
            row = builds.run_details(project, pilots[0])
        Path(row['directory'], 'work.json').write_text('{}')
        actual = [self.trial('first', batch=1, steps=11), self.trial('second', batch=3, steps=3)]
        checked = v1.budget(self.folder, pilots, flops=ceiling, verify=actual)
        served = Service(self.folder)
        self.addCleanup(served.close)
        args = dict(runs=pilots, flops=str(ceiling), verify=actual)
        self.assertEqual(served.call('training_budget', args, agent('inspect'))['forecast'], checked)
        self.assertEqual(forecast['runs'], checked['runs'])
        self.assertEqual([r['run'] for r in checked['verified']], actual)
        args = ['budget', self.folder, *pilots, '--flops', ceiling, '--verify', *actual]
        cli = run(*args, '--json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), checked)
        text = run(*args).stdout
        self.assertIn('Verified declared training totals', text)
        self.assertIn(f'Estimated matched capacity · {common} FLOPs per run', text)
        self.assertIn('disk use unmodeled', text)
        self.assertIn(str(common), run('run', self.folder, actual[0]).stdout)
        extra = self.trial('extra', batch=3, steps=4)
        bad = run(*args[:-1], extra, '--json')
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn(f'Expected {common}', bad.stderr)
        self.assertFalse(bad.stdout)
        for verify in ([actual[0]], pilots, actual[::-1], [actual[0], actual[0]], [actual[0], extra]):
            with self.subTest(verify=verify), self.assertRaises(store.ProjectError):
                v1.budget(self.folder, pilots, flops=ceiling, verify=verify)

    def test_cli_and_python_read_frozen_observations_and_check_the_next_run(self):
        pilot = self.trial('pilot')
        with store.open_project(self.folder) as project:
            row = builds.run_details(project, pilot)
        self.assertEqual(sorted(os.listdir(row['product']['directory'])), ['weights.bin'])
        self.assertIn('work_report', row)
        report = row['work_report']
        self.assertEqual(report['window']['units'], 160)
        self.assertGreater(report['window']['data_wait_ns'], 0)
        self.assertGreater(report['window']['compute_ns'], 0)
        self.assertEqual(report['output_bytes'], 1024)
        self.assertGreater(report['overnight_units'], 160)
        self.assertEqual(v1.budget(self.folder, [pilot], hours=1 / 3600)['runs'][0]['budget_units'],
                         max(0, 10**9 - report['outside_ns']) * 160 // report['window']['elapsed_ns'])
        forecast = v1.budget(self.folder, [pilot], hours=2, units=320)
        predicted = forecast['runs'][0]
        self.assertEqual(predicted['fixed_output_bytes'], 1024)
        self.assertEqual(predicted['linear_output_bytes'], 2048)
        self.assertTrue(predicted['target_fits'])
        self.assertFalse(v1.budget(self.folder, [pilot], hours=1 / 3600, units=10**10)['runs'][0]['target_fits'])
        self.assertEqual(predicted['budget_linear_output_bytes'], (predicted['budget_units'] * 1024 + 159) // 160)
        self.assertAlmostEqual(predicted['target_seconds'], row['seconds'] + report['window']['elapsed_ns'] / 1e9)
        Path(row['directory'], 'work.json').write_text('{}')
        actual = self.trial('longer', steps=10)
        other = self.trial('larger', batch=16)
        checked = v1.budget(self.folder, [pilot], hours=2, units=320, actual=actual)
        self.assertEqual(checked['runs'], forecast['runs'])
        self.assertEqual(checked['actual']['fixed_output_error_bytes'], 0)
        self.assertEqual(checked['actual']['linear_output_error_bytes'], 1024)
        self.assertAlmostEqual(checked['actual']['time_error_seconds'],
                               predicted['target_seconds'] - checked['actual']['seconds'])
        shown = run('budget', self.folder, pilot[:10], '--hours', '2', '--units', '320', '--actual', actual, '--json')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertEqual(json.loads(shown.stdout), checked)
        comparison = run('budget', self.folder, pilot, other, '--hours', '2', '--units', '320')
        self.assertEqual(comparison.returncode, 0, comparison.stderr)
        for word in ('tokens/s', 'fp32', '320 tokens', '8', '16', 'estimate'):
            self.assertIn(word, comparison.stdout)
        detail = run('run', self.folder, pilot)
        self.assertIn('tokens/s', detail.stdout)
        self.assertIn('8 h', detail.stdout)
        for kwargs in (dict(actual=pilot), dict(actual=other), dict(actual=actual, units=100),
                       dict(hours=False), dict(hours=float('nan')), dict(units=0)):
            with self.subTest(kwargs=kwargs), self.assertRaises(store.ProjectError):
                v1.budget(self.folder, [pilot], **kwargs)
        for runs in ([], [pilot, pilot[:8]], [pilot] * 17, pilot):
            with self.subTest(runs=runs), self.assertRaises(store.ProjectError):
                v1.budget(self.folder, runs)

    def test_different_work_or_missing_window_cannot_be_pooled(self):
        pilot = self.trial('pilot')
        file = self.root / 'fit.py'
        file.write_text(file.read_text().replace("'tokens'", "'images'"))
        different = self.trial('other')
        with self.assertRaisesRegex(store.ProjectError, 'same work unit'):
            v1.budget(self.folder, [pilot, different])
        file.write_text(file.read_text().replace('meter.publish()', ''))
        unmeasured = self.trial('unmeasured')
        with self.assertRaisesRegex(store.ProjectError, 'measurement'):
            v1.budget(self.folder, [unmeasured])

    def test_invalid_private_measurement_preserves_the_model_and_refuses_forecast(self):
        (self.root / 'fit.py').write_text("""import os, pathlib, sys
pathlib.Path(sys.argv[1], 'weights.bin').write_bytes(b'contents')
pathlib.Path(os.environ['TULDOK_WORK_REPORT']).symlink_to('/dev/zero')
""")
        pilot = self.trial('unsafe')
        with store.open_project(self.folder) as project:
            row = builds.run_details(project, pilot)
        self.assertEqual(row['work_report']['status'], 'invalid')
        with self.assertRaisesRegex(store.ProjectError, 'measurement'):
            v1.budget(self.folder, [pilot])
