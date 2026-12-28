"""A private GPU policy exercises real build admission and cleanup on CPU fixtures only."""
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, environments, gpu_guard, gpu_probe, launcher, plan, store

STAND_IN = Path(__file__).with_name("project_gpu_probe_stand_in.py")


class Admission(BuildCase):
    def test_policy_is_visible_in_review_without_device_access(self):
        with mock.patch.dict(os.environ, {'TULDOK_GPU_RESERVE_MIB': '3072', 'TULDOK_GPU_LIMIT_MIB': '4096'}):
            with self.opened() as project:
                made = plan.review(project, ['steps/gpu-one'])
            self.assertIn('3072 MiB', ' '.join(made['notes']))
            self.assertIn('4096 MiB', ' '.join(made['notes']))
            self.assertEqual(made.review['gpu_policy'], dict(reserve_mib=3072, limit_mib=4096))

    def test_approval_does_not_survive_budget_removal(self):
        with mock.patch.dict(os.environ, {'TULDOK_GPU_RESERVE_MIB': '2048'}):
            made = self.plan('steps/gpu-one')
            del os.environ['TULDOK_GPU_RESERVE_MIB']
            with self.assertRaisesRegex(store.ProjectError, 'GPU'):
                builds.execute(self.folder, made, confirm=lambda _: True)
            self.assertEqual(self.runs(), [])

    def test_malformed_setting_cannot_disable_guard_or_block_cpu(self):
        with mock.patch.dict(os.environ, {'TULDOK_GPU_RESERVE_MIB': '0'}):
            self.assertTrue(self.build('datasets/numbers')['ok'])
            with self.assertRaisesRegex(store.ProjectError, 'TULDOK_GPU_RESERVE_MIB'):
                self.plan('steps/gpu-one')
            del os.environ[gpu_guard.RESERVE]
            os.environ[gpu_guard.LIMIT] = '1024'
            with self.assertRaisesRegex(store.ProjectError, 'TULDOK_GPU_RESERVE_MIB'):
                self.plan('steps/gpu-one')


def reading(free=12000, **change):
    return dict({'total': 24576 * gpu_guard.MIB, 'free': free * gpu_guard.MIB,
                 'compute': [], 'utilization': 13}, **change)


class Protocol(unittest.TestCase):
    def test_optional_binding_missing_and_initialization_failure_return_only_a_category(self):
        broken = mock.Mock()
        broken.nvmlInit.side_effect = RuntimeError('private driver details')
        for binding, code in [(None, 'missing'), (broken, 'driver')]:
            with self.subTest(code=code), mock.patch.dict(sys.modules, {'pynvml': binding}), \
                    mock.patch.object(sys, 'stdout', io.StringIO()) as output:
                gpu_probe.main()
                self.assertEqual(json.loads(output.getvalue()), {'error': code})

    def test_one_device_replies_once_per_query_and_releases_the_binding(self):
        binding = mock.Mock()
        binding.nvmlDeviceGetCount.return_value = 1
        binding.nvmlDeviceGetMigMode.return_value = (0, 0)
        binding.nvmlDeviceGetMemoryInfo.return_value = SimpleNamespace(total=4096, free=1024)
        binding.nvmlDeviceGetComputeRunningProcesses.return_value = []
        binding.nvmlDeviceGetUtilizationRates.return_value = SimpleNamespace(gpu=0)
        with mock.patch.dict(sys.modules, {'pynvml': binding}), \
                mock.patch.object(sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(b'..'))), \
                mock.patch.object(sys, 'stdout', io.StringIO()) as output:
            gpu_probe.main()
            self.assertEqual([gpu_guard.checked(json.loads(line)) for line in output.getvalue().splitlines()],
                             [(4096, 1024, 0, [])] * 2)
        binding.nvmlShutdown.assert_called_once()

    def test_only_supported_single_device_reports_pass(self):
        self.assertEqual(gpu_guard.checked(reading(utilization=None))[2], None)
        for sample in [None, [], {}, {'error':'inventory'}, {'error':'driver'}, {'error':'missing'},
                       reading(-1), reading(30000), reading(total=True), reading(utilization=101),
                       reading(compute=[[1, None]]), reading(compute=[[1, 1], [1, 1]]),
                       reading(compute=[[1, 2**64 - 1]]), reading(compute=[[True, 0]]),
                       reading(compute=[[2, -1]]), reading(compute='unavailable')]:
            with self.subTest(sample=sample), self.assertRaises(gpu_guard.Stop):
                gpu_guard.checked(sample)

    def test_probe_without_physical_device_through_injected_binding(self):
        class Unsupported(Exception):
            pass
        nvml = mock.Mock(NVMLError_NotSupported=Unsupported)
        nvml.nvmlDeviceGetMemoryInfo.return_value = SimpleNamespace(total=8192, free=2048)
        nvml.nvmlDeviceGetComputeRunningProcesses.return_value = [SimpleNamespace(pid=1234, usedGpuMemory=256)]
        nvml.nvmlDeviceGetUtilizationRates.side_effect = Unsupported
        self.assertEqual(gpu_probe.sample(nvml, 'fixture'),
                         dict(total=8192, free=2048, compute=[[1234, 256]], utilization=None))
        nvml.nvmlDeviceGetCount.return_value = 2
        self.assertEqual(gpu_probe.serve(nvml), 'inventory')
        nvml.nvmlShutdown.assert_called_once()
        nvml.nvmlDeviceGetHandleByIndex.assert_not_called()

    def test_dead_or_blocked_monitor_is_bounded_and_is_reaped(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            helper = root / 'probe.py'
            shutil.copyfile(STAND_IN, helper)
            for bad, code in [('hang', 'timeout'), ('oversized', 'invalid'), ('exit', 'driver')]:
                (root / 'readings.json').write_text(json.dumps([bad]))
                with self.subTest(bad=bad), mock.patch.object(gpu_guard, 'PROBE', helper), \
                        mock.patch.object(gpu_guard, 'TIMEOUT', 0.5):
                    started = time.monotonic()
                    with self.assertRaises(gpu_guard.Stop) as stop:
                        with gpu_guard.Probe() as probe:
                            probe.read()
                    self.assertEqual(stop.exception.code, code)
                    self.assertLess(time.monotonic() - started, 3)
                    self.assertIsNotNone(probe.child.returncode)


class Monitored(BuildCase):
    target = 'steps/gpu-one'

    def setUp(self):
        super().setUp()
        self.helper = self.temporary / 'probe.py'
        shutil.copyfile(STAND_IN, self.helper)
        for patch in (mock.patch.object(gpu_guard, 'PROBE', self.helper),
                      mock.patch.dict(os.environ, {gpu_guard.RESERVE: '3000', gpu_guard.LIMIT: '6000',
                                                   'CUDA_VISIBLE_DEVICES': ''})):
            patch.start()
            self.addCleanup(patch.stop)
        self.readings(reading())

    def readings(self, *values):
        (self.temporary / 'readings.json').write_text(json.dumps(values))

    def command(self, body):
        self.write_code('hold.py', f"""import os, pathlib, sys, time
assert os.environ['CUDA_VISIBLE_DEVICES'] == ''
pathlib.Path({str(self.temporary / 'pid')!r}).write_text(str(os.getpid()))
{body}
pathlib.Path(sys.argv[2], 'times.json').write_text('{{}}')
""")
        self.commit('CPU stand-in with PID evidence')

    def detail(self):
        with self.opened() as project:
            return builds.run_details(project, builds.runs(project, self.target)[0]['id'])

    def test_short_success_does_not_report_zero_as_a_peak(self):
        done = self.build(self.target, extra_env={'BUILDABLE_HOLD_SECONDS': '0.01'})
        self.assertTrue(done['ok'], done)
        report = self.detail()['gpu_report']
        self.assertEqual(report['samples'], 0)
        self.assertIsNone(report['peak_compute_bytes'])
        self.assertIsNone(report['peak_utilization_pct'])
        self.assertEqual(report['initial_free_bytes'], 12000 * gpu_guard.MIB)

    def test_cuda_admission_precedes_interpreter_probe_and_binding_change(self):
        ref = 'environments/test-python'
        self.edit(ref, lambda doc: doc.update(device='cuda'))
        self.readings(reading(100))
        with self.opened() as project, mock.patch.object(environments, 'probe') as probe, \
                mock.patch.object(environments, '_store') as save:
            with self.assertRaisesRegex(store.ProjectError, 'reserve'):
                environments.check(project, ref)
            with self.assertRaisesRegex(store.ProjectError, 'reserve'):
                environments.connect(project, ref, '/usr/bin/python3')
            probe.assert_not_called()
            save.assert_not_called()

    def test_cancellation_during_second_reading_does_not_start_a_trainer(self):
        sample = gpu_guard.Monitor.sample

        def cancel(monitor, probe, *, running):
            if monitor.report['total_bytes'] is not None:
                with self.opened() as project:
                    builds.cancel(project, monitor.run_id)
            sample(monitor, probe, running=running)

        with mock.patch.object(gpu_guard.Monitor, 'sample', cancel), mock.patch.object(launcher, 'run') as start:
            self.assertFalse(self.build(self.target)['ok'])
            start.assert_not_called()
            self.assertEqual(self.detail()['state'], 'cancelled')

    def test_source_change_during_device_query_cannot_launch_scratch_code(self):
        sample = gpu_guard.Monitor.sample

        def edit(monitor, probe, *, running):
            if monitor.report['total_bytes'] is not None:
                self.write_code('hold.py', 'raise AssertionError("never run this")')
            sample(monitor, probe, running=running)

        with mock.patch.object(gpu_guard.Monitor, 'sample', edit), mock.patch.object(launcher, 'run') as start:
            self.assertFalse(self.build(self.target, scratch=True)['ok'])
            start.assert_not_called()
            self.assertIn('changed', self.detail()['problem'])

    def test_unready_cuda_environment_stops_estimates_before_repeated_checks(self):
        self.edit('environments/test-python', lambda doc: doc.update(device='cuda'))
        for ref in (self.target, 'steps/gpu-two'):
            self.edit(ref, lambda doc: doc['run'].update(estimate={'command': ['python', 'hold.py']}))
        self.commit('Estimates need a fresh CUDA check')
        self.readings({'error': 'driver'})
        with mock.patch.object(environments, 'probe') as probe:
            steps = builds.estimate(self.folder, [self.target, 'steps/gpu-two'])['steps']
            probe.assert_not_called()
        self.assertEqual([s['result'] for s in steps], ['failed', 'skipped'])
        self.assertIn('GPU problem', steps[1]['reason'])
        self.assertEqual((self.temporary / 'count').read_text(), '1\n')

    def test_before_launch_refuses_pressure_and_other_work_and_no_product(self):
        for sample, reason in [(reading(2000), 'reserve'), (reading(8999), 'capacity'),
                               (reading(compute=[[os.getpid(), 1024]]), 'external'),
                               ({'error': 'driver'}, 'driver'), ({'error': 'missing'}, 'missing')]:
            with self.subTest(reason=reason), mock.patch.object(launcher, 'run') as start:
                self.readings(sample)
                result = self.build(self.target)
                self.assertFalse(result['ok'])
                start.assert_not_called()
                detail = self.detail()
                self.assertEqual(detail['gpu_report']['stop'], reason)
                self.assertFalse(detail['product'])
                self.assertNotIn('None', detail['problem'])

    def test_success_tracks_exact_process_bytes_and_maxima_and_cli(self):
        self.command('time.sleep(1.6)')
        self.readings(reading(9000), reading(9000), reading(8100, own=700 * gpu_guard.MIB, utilization=83),
                      reading(7900, own=1200 * gpu_guard.MIB, utilization=22))
        self.assertTrue(self.build(self.target)['ok'])
        record = self.detail()
        report = record['gpu_report']
        self.assertGreaterEqual(report['samples'], 2)
        self.assertEqual(report['peak_compute_bytes'], 1200 * gpu_guard.MIB)
        self.assertEqual(report['min_free_bytes'], 7900 * gpu_guard.MIB)
        self.assertEqual(report['peak_utilization_pct'], 83)
        self.assertIsNone(report['stop'])
        shown = run('run', self.folder, record['id'])
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('1200 MiB', shown.stdout)
        self.assertIn('83%', shown.stdout)
        self.assertEqual(json.loads(run('run', self.folder, record['id'], '--json').stdout)['gpu_report'], report)

    def test_loss_of_headroom_or_telemetry_stops_only_this_run(self):
        self.command('time.sleep(15)')
        for sample, reason in [(reading(2999), 'reserve'), (reading(6000, own=6500 * gpu_guard.MIB), 'limit'),
                               (reading(compute=[[os.getpid(), 100]]), 'external'),
                               ({'error':'driver'}, 'driver'), ('hang', 'timeout')]:
            with self.subTest(reason=reason), mock.patch.object(gpu_guard, 'TIMEOUT', 0.6):
                self.readings(reading(), reading(), sample)
                result = self.build(self.target)
                self.assertFalse(result['ok'])
                record = self.detail()
                self.assertEqual(record['gpu_report']['stop'], reason)
                self.assertEqual(record['state'], 'failed')
                self.assertLess(record['seconds'], 6)
                self.assertEqual(launcher.strays(record['id']), [])
                self.assertFalse(record['product'])
                self.assertFalse(Path('/proc', (self.temporary / 'pid').read_text()).exists())
                self.assertTrue(Path('/proc', str(os.getpid())).exists())

    def test_oom_is_reported_without_reprinting_trainer_data(self):
        self.command('sys.exit("torch.OutOfMemoryError: CUDA out of memory. private input")')
        self.assertFalse(self.build(self.target)['ok'])
        record = self.detail()
        self.assertEqual(record['gpu_report']['stop'], 'oom')
        self.assertIn('CUDA out of memory', record['problem'])
        self.assertNotIn('private input', record['problem'])
        self.assertIn('private input', launcher.progress(record['directory'])['stderr'])

    def test_disabled_monitor_still_diagnoses_explicit_cuda_oom(self):
        del os.environ[gpu_guard.RESERVE], os.environ[gpu_guard.LIMIT]
        self.command('sys.exit("CUDA error: out of memory")')
        self.assertFalse(self.build(self.target)['ok'])
        record = self.detail()
        self.assertNotIn('gpu_report', record)
        self.assertIn('CUDA out of memory', record['problem'])
        self.assertFalse((self.temporary / 'count').exists())

    def test_estimate_batch_ends_after_unsafe_reading(self):
        self.edit('recipes/fit-b', lambda doc: doc['run'].update(estimate={'command': ['python', 'train.py']}))
        for ref in ('recipes/fit-a', 'recipes/fit-b'):
            self.edit(ref, lambda doc: doc['run'].update(resources={'gpu': True}))
        self.commit('Declare GPU estimates')
        self.assertTrue(self.build('datasets/numbers')['ok'])
        self.readings({'error':'driver'})
        steps = builds.estimate(self.folder, ['recipes/fit-a', 'recipes/fit-b'])['steps']
        self.assertEqual([s['result'] for s in steps], ['failed', 'skipped'])
        self.assertEqual(steps[0]['gpu_report']['stop'], 'driver')
        self.assertIn('GPU problem', steps[1]['reason'])
        self.assertEqual((self.temporary / 'count').read_text(), '1\n')
