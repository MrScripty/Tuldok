"""A private GPU policy exercises real build admission and cleanup on CPU fixtures only."""
import io
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest import mock

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, environments, gpu_guard, gpu_probe, launcher, plan, store, v1

STAND_IN = Path(__file__).with_name("project_gpu_probe_stand_in.py")


class FixturePolicy(BuildCase):
    def setUp(self):
        host = {gpu_guard.RESERVE: 'bad', gpu_guard.LIMIT: '6144', gpu_guard.BACKGROUND: '128'}
        self.enterContext(mock.patch.dict(os.environ, host))
        self.addCleanup(lambda: self.assertEqual({k: os.environ.get(k) for k in host}, host))
        super().setUp()

    def test_cpu_fixture_starts_without_host_policy(self):
        self.assertIsNone(gpu_guard.policy())
        with self.opened() as project:
            self.assertIsNone(plan.review(project, ['steps/gpu-one']).review.get('gpu_policy'))


class Admission(BuildCase):
    def test_background_allowance_is_reviewed_and_pinned(self):
        with mock.patch.dict(os.environ, {'TULDOK_GPU_RESERVE_MIB': '8192', 'TULDOK_GPU_BACKGROUND_MIB': '128'}):
            with self.opened() as project:
                made = plan.review(project, ['steps/gpu-one'])
            self.assertIn('128 MiB', ' '.join(made['notes']))
            self.assertEqual(made.review['gpu_policy']['background_mib'], 128)
            os.environ['TULDOK_GPU_BACKGROUND_MIB'] = '256'
            with self.assertRaisesRegex(store.ProjectError, 'GPU'):
                builds.execute(self.folder, made, confirm=lambda _: True)
            del os.environ['TULDOK_GPU_RESERVE_MIB']
            with self.assertRaisesRegex(store.ProjectError, 'TULDOK_GPU_RESERVE_MIB'):
                gpu_guard.policy()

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


class Status(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(mock.patch.dict(os.environ, {
            'TULDOK_PROJECT_HOME': str(self.home), gpu_guard.RESERVE: '8192',
            gpu_guard.LIMIT: '1024', gpu_guard.BACKGROUND: '128', 'CUDA_VISIBLE_DEVICES': ''}))
        stack.enter_context(mock.patch.object(gpu_guard, 'PROBE', self.home / 'probe.py'))
        shutil.copyfile(STAND_IN, gpu_guard.PROBE)
        self.client = [[os.getpid(), 53 * gpu_guard.MIB]]

    def readings(self, *values):
        (self.home / 'readings.json').write_text(json.dumps(values))

    def cli(self, code, *options):
        from tuldok_project import __main__
        with mock.patch('sys.stdout', new_callable=io.StringIO) as out:
            self.assertEqual(__main__.main(['gpu-status', *options]), code)
        return out.getvalue()

    def test_background_refusal_identifies_the_dominant_allocation_without_a_pid(self):
        small, large = 44 * gpu_guard.MIB, 646 * gpu_guard.MIB
        clients = [[os.getpid(), small], [os.getppid(), large]]
        self.readings(reading(compute=clients, utilization=91))
        report = v1.gpu_status()
        self.assertEqual(report['status'], 'background')
        self.assertEqual(report['memory_check']['shortfall_bytes'], 0)
        self.assertEqual(report['background_check'], dict(client_count=2, largest_client_bytes=large,
                                                          excess_bytes=562 * gpu_guard.MIB))
        self.assertEqual(json.loads(self.cli(3, '--json')), report)
        text = self.cli(3)
        self.assertIn('2 compute clients', text)
        self.assertIn('largest 646 MiB', text)
        self.assertIn('562 MiB over', text)
        self.assertIn('One client alone', text)
        self.assertNotIn('refused_compute', report)

    def test_combined_excess_uses_only_the_failing_observation(self):
        def sample(size):
            return reading(utilization=1, compute=[[os.getpid(), 64 * gpu_guard.MIB], [os.getppid(), size]])

        self.readings(sample(64 * gpu_guard.MIB), sample(64 * gpu_guard.MIB + 1))
        with mock.patch.object(gpu_guard.time, 'sleep'):
            report = v1.gpu_status(observe_seconds=10)
            text = self.cli(3, '--observe', '10')
        self.assertEqual(report['status'], 'background')
        self.assertEqual(report['observation']['checks_passed'], 1)
        self.assertEqual(report['background_check'], dict(client_count=2, largest_client_bytes=64 * gpu_guard.MIB + 1,
                                                          excess_bytes=1))
        self.assertIn('1 byte over', text)
        self.assertIn('Each client fits', text)
        self.readings(sample(64 * gpu_guard.MIB))
        self.assertNotIn('background_check', v1.gpu_status())
        self.readings(reading(compute=[[os.getpid(), 129 * gpu_guard.MIB]]))
        self.assertIn('1 compute client ·', self.cli(3))
        with mock.patch.object(gpu_guard.launcher, 'process_status', return_value=None):
            self.assertNotIn('background_check', v1.gpu_status())

    def test_aggregate_readings_and_cli_agree_without_a_launch(self):
        self.readings(*(reading(compute=self.client, utilization=busy) for busy in (13, 9, 6)))
        with mock.patch.object(gpu_guard.time, 'sleep'):
            report = v1.gpu_status()
            self.assertEqual(json.loads(self.cli(0, '--json')), report)
        self.assertEqual(report['status'], 'passed')
        self.assertEqual(report['samples'], [dict(total_bytes=24576 * gpu_guard.MIB,
                                                  free_bytes=12000 * gpu_guard.MIB,
                                                  client_bytes=53 * gpu_guard.MIB,
                                                  utilization_pct=busy) for busy in (13, 9, 6)])
        self.readings(reading(compute=self.client, utilization=4))
        text = self.cli(0)
        self.assertIn('53 MiB', text)
        self.assertIn('128 MiB', text)
        self.assertIn('8192 MiB', text)
        self.assertIn('1024 MiB', text)
        with builds.gpu_slot(True):
            self.assertEqual(json.loads(self.cli(3, '--json'))['status'], 'busy')
        self.assertEqual(len((self.home / 'count').read_text().splitlines()), 7)

    def test_refusals_keep_measurements_and_never_retry_failed_telemetry(self):
        self.readings(reading(compute=self.client), dict(error='driver'), reading())
        report = json.loads(self.cli(3, '--json'))
        self.assertEqual((report['status'], len(report['samples'])), ('driver', 1))
        self.assertNotIn('memory_check', report)
        self.assertEqual((self.home / 'count').read_text().splitlines(), ['1', '2'])
        for row, expected in [(reading(9000), 'capacity'), (reading(8000), 'reserve'),
                              (reading(compute=self.client, utilization=None), 'idle'),
                              (reading(compute=[[os.getpid(), 129 * gpu_guard.MIB]]), 'background')]:
            self.readings(row)
            self.assertEqual(v1.gpu_status()['status'], expected)
        self.readings(reading(compute=[[os.getpid(), 128 * gpu_guard.MIB + 1]]))
        self.assertIn('134,217,729 bytes', self.cli(3))
        del os.environ[gpu_guard.BACKGROUND]
        self.readings(reading(compute=self.client, utilization=4))
        self.assertIn(gpu_guard.BACKGROUND, self.cli(3))
        self.assertEqual(v1.gpu_status()['status'], 'external')

    def test_invalid_or_disabled_policy_skips_probe(self):
        del os.environ[gpu_guard.RESERVE]
        self.assertIn(gpu_guard.RESERVE, self.cli(2))
        del os.environ[gpu_guard.BACKGROUND], os.environ[gpu_guard.LIMIT]
        self.assertEqual(json.loads(self.cli(3, '--json'))['status'], 'disabled')
        self.assertFalse((self.home / 'count').exists())

    def test_observation_stops_on_a_new_client_even_below_the_desktop_allowance(self):
        quiet = reading(utilization=2)
        self.readings(quiet, reading(compute=self.client, utilization=2), quiet)
        self.assertEqual(v1.gpu_status()['status'], 'passed')
        report = json.loads(self.cli(3, '--observe', '30', '--json'))
        self.assertEqual(report['status'], 'external')
        self.assertEqual(report['refused_compute'], dict(bytes=53 * gpu_guard.MIB, reason='new'))
        self.assertEqual(len(report['samples']), 1)
        observed = report['observation']
        self.assertEqual((observed['checks_passed'], observed['readings']), (1, 2))
        self.assertEqual(observed['peak_client_bytes'], 53 * gpu_guard.MIB)
        self.assertEqual(set(report['samples'][0]), {'free_bytes', 'total_bytes', 'client_bytes', 'utilization_pct'})
        self.assertEqual((self.home / 'count').read_text().splitlines(), ['1', '1', '2'])

    def test_arrival_distinguishes_the_refused_allocation_from_the_total(self):
        # Recreate the observed aggregate with two clients and a known arrival.
        total = 169648128
        first = self.client[0][1]
        appeared = total - first
        before = reading(compute=self.client, utilization=3)
        after = reading(compute=self.client + [[os.getppid(), appeared]], utilization=3)
        self.readings(before, before, before, before, after)
        with mock.patch.object(gpu_guard.time, 'sleep'):
            report = v1.gpu_status(observe_seconds=5)
            cli = json.loads(self.cli(3, '--observe', '5', '--json'))
            text = self.cli(3, '--observe', '5')
        for result in (report, cli):
            self.assertEqual(result['status'], 'external')
            self.assertEqual(result['observation']['checks_passed'], 4)
            self.assertEqual(result['samples'][0]['client_bytes'], total)
            self.assertEqual(result['refused_compute'], dict(bytes=appeared, reason='new'))
            self.assertNotIn(gpu_guard.BACKGROUND, result['message'])
        self.assertIn('client appeared', text)
        self.assertIn(f'{appeared:,} bytes', text)
        self.assertIn('Wait', text)

    def test_external_reason_is_optional_and_never_carries_an_identity(self):
        self.readings(reading(compute=self.client, utilization=3))
        for status, reason in [(None, 'unavailable'), ((123, True), 'exited')]:
            with mock.patch.object(launcher, 'process_status', return_value=status):
                report = v1.gpu_status()
                self.assertEqual(report['refused_compute'], dict(bytes=53 * gpu_guard.MIB, reason=reason))
        with mock.patch.object(gpu_guard.os, 'getuid', return_value=os.getuid() + 1):
            self.assertEqual(v1.gpu_status()['refused_compute'], dict(bytes=53 * gpu_guard.MIB, reason='owner'))
        self.assertNotIn('refused_compute', v1.gpu_status())
        del os.environ[gpu_guard.BACKGROUND]
        report = json.loads(self.cli(3, '--json'))
        self.assertEqual(report['refused_compute'], dict(bytes=53 * gpu_guard.MIB, reason='disabled'))

    def test_observation_releases_the_slot_and_never_retries_a_failed_probe(self):
        self.readings(reading(utilization=4), dict(error='driver'), reading(utilization=4))
        failed = v1.gpu_status(observe_seconds=30)
        self.assertEqual(failed['status'], 'driver')
        self.assertNotIn('refused_compute', failed)
        self.assertEqual(failed['observation']['readings'], 1)
        self.assertEqual(failed['samples'], [])
        with ExitStack() as stack:
            def seize_slot(seconds):
                stack.enter_context(builds.gpu_slot(True))
            with mock.patch.object(gpu_guard, 'time', wraps=time) as clock:
                clock.sleep.side_effect = seize_slot
                busy = v1.gpu_status(observe_seconds=30)
                clock.sleep.assert_called_once_with(0.5)
        self.assertEqual(busy['status'], 'busy')
        self.assertNotIn('memory_check', busy)
        self.assertNotIn('memory_check', failed)
        self.assertEqual(busy['observation']['checks_passed'], 1)
        self.assertEqual(busy['samples'], [])

    def test_interrupting_observation_reaps_the_probe_and_leaves_the_slot_free(self):
        self.readings(reading(utilization=2))
        with mock.patch.object(gpu_guard, 'time', wraps=time) as clock, \
                mock.patch('sys.stderr', new_callable=io.StringIO) as errors, \
                mock.patch.object(gpu_guard._StatusProbe, '__enter__', autospec=True) as start:
            started = []

            def enter(probe):
                started.append(probe)
                return gpu_guard.Probe.__enter__(probe)

            start.side_effect = enter
            clock.sleep.side_effect = KeyboardInterrupt
            self.assertEqual(self.cli(130, '--observe', '20', '--json'), '')
            self.assertIn('cancelled', errors.getvalue())
            self.assertIsNotNone(started[0].child.poll())
        with builds.gpu_slot(True):
            pass

    def test_observation_detects_replaced_clients_and_summarizes_the_refused_reading(self):
        self.readings(reading(12000, compute=self.client, utilization=4),
                      reading(11000, compute=self.client, utilization=4))
        with mock.patch.object(launcher, 'process_status', side_effect=[(123, False), (124, False)]):
            text = self.cli(3, '--observe', '2')
        self.assertIn('11,000 MiB', text)
        self.assertIn('peak compute clients 53 MiB', text)
        self.assertIn('2 readings', text)
        self.assertIn('client start time changed', text)
        with builds.gpu_slot(True):
            self.assertEqual(v1.gpu_status(observe_seconds=1)['status'], 'busy')

    def test_memory_shortfall_is_visible_even_when_client_policy_refuses_first(self):
        mib = gpu_guard.MIB
        os.environ[gpu_guard.LIMIT] = '6144'
        self.readings(reading(875, total=24463 * mib, compute=[[os.getpid(), 22413 * mib]], utilization=80))
        report = v1.gpu_status()
        self.assertEqual(report['status'], 'background')
        self.assertEqual(report['memory_check'], dict(
            min_free_bytes=875*mib, required_free_bytes=14336*mib, shortfall_bytes=13461*mib,
            available_budget_mib=0, exceeds_total=False))
        self.assertEqual(report, json.loads(self.cli(3, '--json')))
        text = self.cli(3)
        self.assertIn('13,461 MiB short', text)
        self.assertIn('14,336 MiB required', text)
        self.assertEqual(len((self.home / 'count').read_text().splitlines()), 3)

    def test_final_refused_reading_counts_towards_the_memory_gap(self):
        self.readings(reading(), reading(9000))
        report = v1.gpu_status(observe_seconds=1)
        self.assertEqual(report['status'], 'capacity')
        self.assertEqual(report['observation']['checks_passed'], 1)
        self.assertEqual(report['memory_check']['shortfall_bytes'], 216 * gpu_guard.MIB)
        self.assertEqual(report['memory_check']['available_budget_mib'], 808)

    def test_budget_is_floored_and_distinguishes_impossible_policy_from_capacity(self):
        mib = gpu_guard.MIB
        self.readings(reading(9216))
        self.assertEqual(v1.gpu_status()['memory_check']['available_budget_mib'], 1024)
        self.readings(dict(reading(), free=9216*mib - 1))
        result = json.loads(self.cli(3, '--json'))
        self.assertEqual(result['status'], 'capacity')
        self.assertEqual(result['memory_check']['shortfall_bytes'], 1)
        self.assertEqual(result['memory_check']['available_budget_mib'], 1023)
        self.assertIn('1 byte short', self.cli(3))
        self.readings(reading(9000, total=9000*mib))
        self.assertTrue(v1.gpu_status()['memory_check']['exceeds_total'])
        self.assertIn('exceeds total VRAM', self.cli(3))
        del os.environ[gpu_guard.LIMIT]
        self.assertEqual(v1.gpu_status()['memory_check'], dict(
            min_free_bytes=9000*mib, required_free_bytes=8192*mib, shortfall_bytes=0,
            available_budget_mib=808, exceeds_total=False))
        self.assertIn('808 MiB', self.cli(0))

    def test_observation_is_bounded_and_keeps_only_the_last_check_in_samples(self):
        for bad in [True, 0, -1, 301, 1.5, '30']:
            with self.subTest(seconds=bad), self.assertRaises(v1.Error):
                v1.gpu_status(observe_seconds=bad)
        self.assertFalse((self.home / 'count').exists())
        self.readings(reading(11000, compute=self.client, utilization=4), reading(utilization=3))
        report = json.loads(self.cli(0, '--observe', '1', '--json'))
        window = report['observation']
        self.assertEqual(window['requested_seconds'], 1)
        self.assertGreaterEqual(window['elapsed_seconds'], 1)
        self.assertGreaterEqual(window['checks_passed'], 2)
        self.assertEqual(window['min_free_bytes'], 11000 * gpu_guard.MIB)
        self.assertEqual(report['memory_check']['available_budget_mib'], 2808)
        self.assertEqual(window['peak_client_bytes'], 53 * gpu_guard.MIB)
        self.assertEqual(len(report['samples']), 1)
        self.assertEqual(report['samples'][0]['client_bytes'], 0)

    def test_unavailable_lock_does_not_fall_back_to_a_different_home(self):
        os.environ['TULDOK_PROJECT_HOME'] = str(gpu_guard.PROBE)
        self.assertEqual(json.loads(self.cli(3, '--json'))['status'], 'unavailable')
        self.assertFalse((self.home / 'count').exists())


class Desktop(unittest.TestCase):
    def setUp(self):
        self.budget = dict(reserve_mib=8192, limit_mib=1024, background_mib=128)
        self.monitor = gpu_guard.Monitor(self.budget, 'trial')
        self.client = [os.getpid(), 64 * gpu_guard.MIB]

    def observe(self, clients, busy=4, free=12000, running=False):
        probe = mock.Mock()
        probe.read.return_value = gpu_guard.checked(reading(free, compute=clients, utilization=busy))
        self.monitor.sample(probe, running=running)

    def test_long_verification_keeps_admission_policy_and_identity_across_checks(self):
        self.observe([self.client])
        second = threading.Event()
        probe = mock.Mock()
        samples = iter([reading(10240, utilization=4), reading(9400, utilization=4, compute=[self.client])])

        def read():
            result = gpu_guard.checked(next(samples))
            if result[3]:
                second.set()
            return result

        probe.read.side_effect = read
        with mock.patch.object(launcher, 'WATCH_INTERVAL', .05), self.assertRaises(gpu_guard.Stop) as error:
            self.monitor.verify_inputs(probe, lambda: self.assertTrue(second.wait(5)))
        self.assertEqual(error.exception.code, 'external')
        self.assertEqual(self.monitor.report['refused_compute']['reason'], 'new')
        self.assertEqual(self.monitor.report['min_free_bytes'], 9400 * gpu_guard.MIB)
        self.assertEqual(self.monitor.report['samples'], 0)
        self.assertEqual(probe.read.call_count, 2)

    def test_overdue_admission_rechecks_inputs_and_repeated_overlap_is_bounded(self):
        probe = mock.Mock()
        probe.read.return_value = gpu_guard.checked(reading())
        with mock.patch.object(gpu_guard, 'time') as clock:
            clock.monotonic.return_value = 0.0

            def slow():
                clock.monotonic.return_value += 1

            with self.assertRaisesRegex(store.ProjectError, 'overlapped'):
                self.monitor.verify_inputs(probe, slow)
            self.assertEqual(probe.read.call_count, 2)
            verify = mock.Mock()
            self.monitor.verify_inputs(probe, verify)
            verify.assert_called_once()
            self.assertEqual(probe.read.call_count, 2)

    def test_probe_failure_during_verification_is_propagated(self):
        self.observe([])
        for code in ('driver', 'timeout', 'invalid'):
            probe = mock.Mock()
            probe.read.side_effect = gpu_guard.Stop(code)
            with self.subTest(code=code), mock.patch.object(gpu_guard, 'time') as clock:
                clock.monotonic.return_value = 0.0
                with self.assertRaises(gpu_guard.Stop) as error:
                    self.monitor.verify_inputs(probe, lambda: setattr(clock.monotonic, 'return_value', 1.0))
                self.assertEqual(error.exception.code, code)
                probe.read.assert_called_once()

    def test_driver_failure_is_visible_even_when_inputs_also_fail(self):
        failed = threading.Event()
        probe = mock.Mock()

        def read():
            failed.set()
            raise gpu_guard.Stop('driver')

        def changed():
            self.assertTrue(failed.wait(5))
            raise builds.StepProblem('Inputs changed.')

        probe.read.side_effect = read
        with self.assertRaises(gpu_guard.Stop) as stopped:
            self.monitor.verify_inputs(probe, changed)
        self.assertEqual(stopped.exception.code, 'driver')
        probe.read.assert_called_once()

    def test_capacity_and_idle_required_even_for_tiny_clients(self):
        for busy, free, code in [(None, 12000, 'idle'), (11, 12000, 'idle'),
                                 (4, 8191, 'reserve'), (4, 9215, 'capacity')]:
            with self.subTest(code=code), self.assertRaises(gpu_guard.Stop) as stop:
                self.observe([self.client], busy, free)
            self.assertEqual(stop.exception.code, code)

    def desktop_reading(self, busy, free=12000, clients=None):
        return gpu_guard.checked(reading(free, compute=clients if clients is not None else [self.client],
                                         utilization=busy))

    def test_progress_observer_runs_only_after_successful_device_checks(self):
        self.observe([self.client])
        probe = mock.Mock()
        probe.read.side_effect = [self.desktop_reading(4), self.desktop_reading(4, free=100)]
        observe = mock.Mock(return_value=None)

        def launch(*, on_tick, directory):
            self.assertIsNone(on_tick(0.5))
            self.assertIs(on_tick(1.0), launcher.STOP)
            return launcher.Outcome('failed', 1, 1, 0, 0)

        with tempfile.TemporaryDirectory() as directory, mock.patch.object(launcher, 'run', side_effect=launch):
            self.monitor.run(probe, dict(on_tick=observe, directory=directory))
        observe.assert_called_once_with(0.5)
        self.assertEqual(self.monitor.report['stop'], 'reserve')

    def test_brief_device_spike_settles_before_launch(self):
        for values in [(12, 6, 7), (20, 0, 10), (10,)]:
            with self.subTest(values=values), mock.patch.object(gpu_guard.time, 'sleep') as sleep:
                probe = mock.Mock()
                probe.read.side_effect = [self.desktop_reading(value) for value in values]
                self.monitor.sample(probe, running=False)
                self.assertEqual(probe.read.call_count, len(values))
                self.assertEqual(sleep.call_args_list, [mock.call(0.5)] * (len(values) - 1))
                self.assertEqual(self.monitor.report['samples'], 0)

    def test_admission_window_checks_every_reading(self):
        row = self.desktop_reading
        for sequence, reason in [
            ([row(21)], 'idle'), ([row(12), row(21)], 'idle'), ([row(12), row(None)], 'idle'),
            ([row(12), row(9), row(10)], 'idle'), ([row(12), row(0), row(11)], 'idle'),
            ([row(12), row(4, free=9200)], 'capacity'),
            ([row(12), row(4, clients=[[os.getpid(), 129 * gpu_guard.MIB]])], 'background'),
            ([row(12), row(4, clients=[]), row(4)], 'external'),
        ]:
            with self.subTest(reason=reason), mock.patch.object(gpu_guard.time, 'sleep'):
                probe = mock.Mock()
                probe.read.side_effect = sequence
                with self.assertRaises(gpu_guard.Stop) as stop:
                    gpu_guard.Monitor(self.budget, 'trial').sample(probe, running=False)
                self.assertEqual(stop.exception.code, reason)
                self.assertEqual(probe.read.call_count, len(sequence))

    def test_aggregate_limit_and_growth(self):
        pair = [self.client, [os.getppid(), 64 * gpu_guard.MIB]]
        self.observe(pair, busy=10, free=9216)
        pair[1][1] += 1
        with self.assertRaises(gpu_guard.Stop) as stop:
            self.observe(pair, running=True, busy=99)
        self.assertEqual(stop.exception.code, 'background')

    def test_new_and_reused_pids_do_not_inherit_the_allowance(self):
        self.observe([self.client])
        for running in (False, True):
            with self.assertRaises(gpu_guard.Stop):
                self.observe([[os.getppid(), 1]], running=running)
        for status in (None, (0, False), (0, True)):
            with mock.patch.object(launcher, 'process_status', return_value=status), self.assertRaises(gpu_guard.Stop):
                self.observe([self.client], running=True)

    def test_unattributed_compute_keeps_only_the_refused_allocation_and_observation(self):
        for status, reason in [(None, 'unavailable'), ((123, True), 'exited'), ((123, False), 'unattributed')]:
            with self.subTest(status=status):
                self.observe([])
                with mock.patch.object(launcher, 'process_status', return_value=status), \
                        self.assertRaises(gpu_guard.Stop) as stopped:
                    self.observe([[os.getppid(), 17]], running=True)
                self.assertEqual(stopped.exception.code, 'external')
                self.assertEqual(self.monitor.report['refused_compute'], dict(bytes=17, reason=reason))
                self.assertEqual(self.monitor.report['peak_background_bytes'], 0)
                self.assertIsNone(self.monitor.report['peak_compute_bytes'])

    def test_other_user_is_not_an_eligible_client(self):
        with mock.patch.object(os, 'getuid', return_value=-1), self.assertRaises(gpu_guard.Stop):
            self.observe([self.client])

    def test_empty_baseline_cannot_absorb_an_unattributed_trainer(self):
        self.observe([])
        with self.assertRaises(gpu_guard.Stop):
            self.observe([self.client], running=True)

    def test_departed_client_cannot_rejoin_or_supply_trainer_attribution(self):
        self.observe([self.client])
        with mock.patch.object(launcher, 'carries_run', side_effect=AssertionError):
            self.observe([self.client], running=True)
        self.assertIsNone(self.monitor.report['peak_compute_bytes'])
        self.observe([], running=True)
        with self.assertRaises(gpu_guard.Stop):
            self.observe([self.client], running=True)


class TrainerExit(unittest.TestCase):
    def setUp(self):
        self.budget = dict(reserve_mib=8192, limit_mib=1024)
        self.monitor = gpu_guard.Monitor(self.budget, 'trial')
        self.probe = mock.Mock()

    def sample(self, pid, *, mib=200, free=12000):
        self.probe.read.return_value = gpu_guard.checked(reading(free, compute=[[pid, mib * gpu_guard.MIB]]))
        self.monitor.sample(self.probe, running=True)

    @contextmanager
    def trainer(self):
        # The child must have started before the first simulated device allocation.
        with subprocess.Popen([sys.executable, '-I', '-c', 'print("ready", flush=True); input()'],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              env={launcher.RUN_ID_VARIABLE: 'trial'}) as job:
            self.assertTrue(select.select([job.stdout], [], [], 3)[0])
            self.assertEqual(job.stdout.readline(), b'ready\n')
            self.sample(job.pid)
            yield job

    def finish(self):
        with self.trainer() as job:
            job.communicate(input=b'finish\n', timeout=3)
            self.assertEqual(job.returncode, 0)
            return job.pid

    def test_one_delayed_reading_of_a_reaped_trainer_is_still_charged(self):
        for policy in [self.budget, dict(self.budget, background_mib=128)]:
            with self.subTest(policy=policy):
                self.monitor = gpu_guard.Monitor(policy, 'trial')
                pid = self.finish()
                self.sample(pid, mib=400)
                self.assertEqual(self.monitor.report['peak_compute_bytes'], 400 * gpu_guard.MIB)
                with self.assertRaises(gpu_guard.Stop):
                    self.sample(pid)

    def test_final_reading_still_checks_pressure_and_the_job_limit(self):
        for options, expected in [({'mib': 1025}, 'limit'), ({'free': 8191}, 'reserve')]:
            with self.subTest(expected=expected):
                self.monitor = gpu_guard.Monitor(self.budget, 'trial')
                pid = self.finish()
                with mock.patch.object(gpu_guard, '_wait_or_watch_exit') as wait, self.assertRaises(gpu_guard.Stop) as stop:
                    self.sample(pid, **options)
                wait.assert_not_called()
                self.assertEqual(stop.exception.code, expected)

    def test_outsider_preempts_a_pending_exit(self):
        pid = self.finish()
        self.probe.read.return_value = gpu_guard.checked(reading(12000, compute=[[pid, 1], [os.getpid(), 1]]))
        with mock.patch.object(gpu_guard, '_wait_or_watch_exit') as wait, self.assertRaises(gpu_guard.Stop) as stop:
            self.monitor.sample(self.probe, running=True)
        self.assertEqual(stop.exception.code, 'external')
        wait.assert_not_called()

    def test_last_thread_exiting_still_requires_exit_confirmation(self):
        pid = os.getpid()
        fields = launcher._stat_fields(pid)
        for threads, flags, delay, allowed in [(1, 4, 350, True), (1, 4, 600, False),
                                                (2, 4, 350, False), (1, 0, 350, False)]:
            with self.subTest(threads=threads, flags=flags, delay=delay):
                fields[17], fields[6] = str(threads).encode(), str(flags).encode()
                with mock.patch.object(launcher, 'carries_run', return_value=True):
                    self.sample(pid)
                with mock.patch.object(launcher, '_stat_fields', return_value=fields), \
                        mock.patch.object(launcher, 'carries_run', return_value=False), \
                        mock.patch.object(gpu_guard.select, 'poll') as poll:
                    poll.return_value.poll.side_effect = lambda ms: [(1, select.POLLIN)] if ms >= delay else []
                    if allowed:
                        self.sample(pid)
                    else:
                        with self.assertRaises(gpu_guard.Stop) as stopped:
                            self.sample(pid)
                        self.assertEqual(stopped.exception.code, 'ownership')

    def test_teardown_hint_requires_a_matching_start_and_readable_flags(self):
        pid = os.getpid()
        fields = launcher._stat_fields(pid)
        start = int(fields[19])
        fields[17], fields[6] = b'1', b'4100'
        with mock.patch.object(launcher, '_stat_fields', return_value=fields):
            self.assertTrue(launcher.last_thread_exiting(pid, start))
            self.assertFalse(launcher.last_thread_exiting(pid, start + 1))
            fields[6] = b'?'
            self.assertFalse(launcher.last_thread_exiting(pid, start))
        with mock.patch.object(launcher, '_stat_fields', side_effect=PermissionError):
            self.assertFalse(launcher.last_thread_exiting(pid, start))

    def test_cancellation_allows_a_slow_confirmed_exit_without_a_teardown_hint(self):
        # Model a driver row surviving the loss of /proc/environ. The custodian
        # has its own cancellation loop and does not depend on the next tick.
        for cancelled, exit_ms, expected in [(False, 350, 'ownership'), (True, 350, None),
                                             (True, 600, 'ownership')]:
            with self.subTest(cancelled=cancelled, exit_ms=exit_ms), tempfile.TemporaryDirectory() as directory:
                monitor = gpu_guard.Monitor(self.budget, 'trial')
                self.probe.read.return_value = gpu_guard.checked(reading(12000, compute=[[os.getpid(), 512]]))

                def launch(*, on_tick, directory):
                    self.assertIsNone(on_tick(1))
                    if cancelled:
                        Path(directory, launcher.CANCEL_FILE).touch()
                    with mock.patch.object(gpu_guard.select, 'poll') as poll:
                        poll.return_value.poll.side_effect = lambda ms: [(1, select.POLLIN)] if ms >= exit_ms else []
                        self.assertIs(on_tick(2), launcher.STOP if expected else None)
                        self.assertLessEqual(poll.return_value.poll.call_args.args[0], 500 if cancelled else 200)
                    return launcher.Outcome('cancelled', -15, 2, 0, 0)

                with mock.patch.object(launcher, 'carries_run', side_effect=[True, False]), \
                        mock.patch.object(launcher, 'run', side_effect=launch):
                    monitor.run(self.probe, dict(directory=directory))
                self.assertEqual(monitor.report['stop'], expected)
                self.assertEqual(monitor.report['peak_compute_bytes'], 512)
                self.assertEqual(monitor.report['samples'], 2)

    def test_custodian_checks_late_exit_without_suspending_other_protections(self):
        pid = os.getpid()
        job = gpu_guard.checked(reading(12000, compute=[[pid, 512]]))
        idle = gpu_guard.checked(reading(12000))
        for case, stop in [('late', None), ('final', None), ('unconfirmed', 'ownership'),
                           ('deadline', 'ownership'),
                           ('pressure', 'reserve'), ('repeat', 'external'), ('error', None)]:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                monitor = gpu_guard.Monitor(self.budget, 'trial')
                extra = {'repeat': job, 'pressure': gpu_guard.checked(reading(8000))}.get(case, idle)
                self.probe.read.side_effect = [job, job, extra]
                clock = mock.Mock(return_value=10.0)
                opened = []

                def pin(target):
                    fd = original(target)
                    opened.append(fd)
                    return fd

                def launch(*, on_tick, directory):
                    self.assertIsNone(on_tick(1))
                    self.assertIsNone(on_tick(2))
                    self.assertTrue(opened)
                    os.fstat(opened[0])
                    if case == 'error':
                        raise RuntimeError('trainer error')
                    clock.return_value += 2.1 if case == 'deadline' else 0.6
                    if case not in ('unconfirmed', 'final'):
                        self.assertIs(on_tick(3), launcher.STOP if stop else None)
                    self.assertIsNone(monitor.jobs.get(pid))
                    return launcher.Outcome('succeeded', 0, 2.5, 0, 100)

                original = os.pidfd_open
                with mock.patch.object(launcher, 'run', launch), \
                        mock.patch.object(launcher, 'carries_run', side_effect=[True, False, False]), \
                        mock.patch.object(launcher, 'last_thread_exiting', return_value=True), \
                        mock.patch.object(os, 'pidfd_open', side_effect=pin), \
                        mock.patch.object(gpu_guard.time, 'monotonic', clock), \
                        mock.patch.object(gpu_guard.select, 'poll') as poll:
                    poll.return_value.poll.side_effect = lambda ms: (
                        [(opened[0], select.POLLIN)] if ms == 0 and clock.return_value > 10
                        and case in ('late', 'final') else [])
                    if case == 'error':
                        with self.assertRaisesRegex(RuntimeError, 'trainer error'):
                            monitor.run(self.probe, dict(directory=directory))
                    else:
                        outcome = monitor.run(self.probe, dict(directory=directory))
                        self.assertEqual(outcome.state, 'failed' if stop else 'succeeded')
                        self.assertEqual(monitor.report['stop'], stop)
                with self.assertRaises(OSError):
                    os.fstat(opened[0])

    def test_exiting_processes_share_one_wait_budget(self):
        pids = [os.getpid(), os.getppid()]
        self.probe.read.return_value = gpu_guard.checked(reading(12000, compute=[[pid, 1] for pid in pids]))
        for hints, budget in [([False, False], 200), ([True, False], 200), ([True, True], 500)]:
            with self.subTest(hints=hints):
                with mock.patch.object(launcher, 'carries_run', return_value=True):
                    self.monitor.sample(self.probe, running=True)
                with mock.patch.object(launcher, 'carries_run', return_value=False), \
                        mock.patch.object(launcher, 'last_thread_exiting', side_effect=hints), \
                        mock.patch.object(gpu_guard.time, 'monotonic', side_effect=[10, 10, 10.125]), \
                        mock.patch.object(gpu_guard.select, 'poll') as poll:
                    poll.return_value.poll.side_effect = lambda ms: [(1, select.POLLIN)] if ms > 0 else []
                    self.monitor.sample(self.probe, running=True)
                    first, second = [call.args[0] for call in poll.return_value.poll.call_args_list]
                    self.assertIn(first, (budget - 1, budget))
                    self.assertIn(second, (budget - 126, budget - 125))
                    self.assertFalse(self.monitor.jobs)

    def test_unreaped_trainer_must_match_the_recorded_start_time(self):
        with self.trainer() as job:
            job.stdin.write(b'finish\n')
            job.stdin.close()
            os.waitid(os.P_PID, job.pid, os.WEXITED | os.WNOWAIT)
            start, exited = launcher.process_status(job.pid)
            self.assertTrue(exited)
            self.assertFalse(gpu_guard._wait_or_watch_exit(job.pid, start + 1, time.monotonic()))
            self.sample(job.pid, mib=300)
            self.assertEqual(self.monitor.report['peak_compute_bytes'], 300 * gpu_guard.MIB)

    def test_missing_attribution_is_not_evidence_of_exit(self):
        pid = os.getpid()
        with mock.patch.object(launcher, 'carries_run', return_value=True):
            self.sample(pid)
        with mock.patch.object(launcher, 'carries_run', return_value=False):
            with self.assertRaises(gpu_guard.Stop) as stopped:
                self.sample(pid)
            self.assertEqual(stopped.exception.code, 'ownership')
            with mock.patch.object(launcher, 'carries_run', return_value=True):
                self.sample(pid)
            with mock.patch.object(os, 'pidfd_open', side_effect=PermissionError), self.assertRaises(gpu_guard.Stop):
                self.sample(pid)
            with mock.patch.object(launcher, 'carries_run', return_value=True):
                self.sample(pid)
            with mock.patch.object(launcher, 'process_status', return_value=(0, True)), self.assertRaises(gpu_guard.Stop):
                self.sample(pid)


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

    def short_report(self, ticks):
        # Choose how often the parent timer fires before the real process exit.
        # Even a short trainer can take longer than a polling interval to start.
        wait = launcher._leader_exited

        def poll(exited, timeout):
            nonlocal ticks
            if ticks:
                ticks -= 1
                return False
            self.assertTrue(wait(exited, 10), 'CPU fixture did not exit')
            return True

        with mock.patch.object(launcher, '_leader_exited', poll):
            done = self.build(self.target, extra_env={'BUILDABLE_HOLD_SECONDS': '0.01'})
        self.assertTrue(done['ok'], done)
        return self.detail()['gpu_report']

    def test_short_success_does_not_report_zero_as_a_peak(self):
        report = self.short_report(0)
        self.assertEqual(report['samples'], 0)
        self.assertIsNone(report['peak_compute_bytes'])
        self.assertIsNone(report['peak_utilization_pct'])
        self.assertEqual(report['initial_free_bytes'], 12000 * gpu_guard.MIB)

    def test_measured_idle_utilization_is_zero_even_without_process_bytes(self):
        self.readings(reading(utilization=0))
        report = self.short_report(1)
        self.assertEqual(report['samples'], 1)
        self.assertIsNone(report['peak_compute_bytes'])
        self.assertEqual(report['peak_utilization_pct'], 0)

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

    def test_other_work_during_slow_input_checks_prevents_even_a_short_launch(self):
        self.command('pass')
        self.readings(reading(), reading(), reading(compute=[[os.getpid(), 200 * gpu_guard.MIB]]))
        verify = builds._Build._verify_inputs

        def slow(build, project, prepared, **kwargs):
            if not kwargs.get('accepting'):
                time.sleep(1.2)
            return verify(build, project, prepared, **kwargs)

        with mock.patch.object(builds._Build, '_verify_inputs', slow):
            done = self.build(self.target)
        record = self.detail()
        self.assertFalse((self.temporary / 'pid').exists(), (done['ok'], record['gpu_report']))
        self.assertFalse(done['ok'])
        self.assertEqual(record['gpu_report']['stop'], 'external')
        self.assertEqual(record['gpu_report']['samples'], 0)
        self.assertFalse(record['product'])

    def test_late_device_query_cannot_hide_an_edit_to_scratch_code(self):
        original = builds._Build._verify_inputs
        sample = gpu_guard.Monitor.sample
        checked = []
        with mock.patch.object(gpu_guard, 'time') as clock, mock.patch.object(launcher, 'run') as start:
            clock.monotonic.side_effect = lambda: time.monotonic() + len(checked)

            def verify(build, project, prepared, **kwargs):
                original(build, project, prepared, **kwargs)
                checked.append(True)

            def edit(monitor, probe, *, running):
                sample(monitor, probe, running=running)
                if checked:
                    self.write_code('hold.py', 'raise AssertionError("never run this")')

            with mock.patch.object(gpu_guard.Monitor, 'sample', edit), \
                    mock.patch.object(builds._Build, '_verify_inputs', verify):
                self.assertFalse(self.build(self.target, scratch=True)['ok'])
            start.assert_not_called()
            self.assertIn('changed', self.detail()['problem'])

    def test_delayed_checks_accept_a_quiet_gpu_and_honor_a_late_cancel(self):
        original = builds._Build._verify_inputs
        sample = gpu_guard.Monitor.sample
        self.command('pass')
        for cancel in (True, False):
            marker = self.temporary / 'pid'
            marker.unlink(missing_ok=True)
            checked = []
            with self.subTest(cancel=cancel), mock.patch.object(gpu_guard, 'time') as clock:
                clock.monotonic.side_effect = lambda: time.monotonic() + bool(checked)

                def verify(build, project, prepared, **kwargs):
                    original(build, project, prepared, **kwargs)
                    if not kwargs.get('accepting'):
                        checked.append(True)

                def refresh(monitor, probe, *, running):
                    sample(monitor, probe, running=running)
                    if checked and not running and cancel:
                        with self.opened() as project:
                            builds.cancel(project, monitor.run_id)

                with mock.patch.object(gpu_guard.Monitor, 'sample', refresh), \
                        mock.patch.object(builds._Build, '_verify_inputs', verify):
                    done = self.build(self.target, scratch=True)
                self.assertEqual(done['ok'], not cancel, done)
                self.assertEqual(marker.exists(), not cancel)
                self.assertEqual(len(checked), 1 if cancel else 2)
                if cancel:
                    self.assertEqual(self.detail()['state'], 'cancelled')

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
                if reason == 'external':
                    self.assertIn('TULDOK_GPU_BACKGROUND_MIB', detail['problem'])
                    self.assertEqual(detail['gpu_report']['refused_compute'], dict(bytes=1024, reason='disabled'))
                    self.assertIn('1,024 bytes', run('run', self.folder, detail['id']).stdout)
                self.assertFalse(detail['product'])
                self.assertNotIn('None', detail['problem'])

    def test_desktop_bytes_stay_out_of_the_training_peak(self):
        os.environ['TULDOK_GPU_BACKGROUND_MIB'] = '128'
        self.command('time.sleep(1.5)')
        desktop = dict(compute=[[os.getpid(), 61 * gpu_guard.MIB]], utilization=4)
        self.readings(reading(**dict(desktop, utilization=12)), reading(**desktop), reading(**desktop),
                      reading(**desktop), reading(**desktop, own=6000 * gpu_guard.MIB))
        self.assertTrue(self.build(self.target)['ok'])
        record = self.detail()
        report = record['gpu_report']
        self.assertEqual(report['peak_compute_bytes'], 6000 * gpu_guard.MIB)
        self.assertEqual(report['peak_background_bytes'], 61 * gpu_guard.MIB)
        self.assertIn('61 MiB', run('run', self.folder, record['id']).stdout)

    def test_background_growth_stops_only_the_managed_job(self):
        os.environ['TULDOK_GPU_BACKGROUND_MIB'] = '128'
        self.command('time.sleep(15)')
        desktop = reading(compute=[[os.getpid(), 60 * gpu_guard.MIB]], utilization=4)
        self.readings(desktop, desktop, reading(compute=[[os.getpid(), 129 * gpu_guard.MIB]]))
        self.assertFalse(self.build(self.target)['ok'])
        record = self.detail()
        self.assertEqual(record['gpu_report']['stop'], 'background')
        self.assertFalse(record['product'])
        self.assertEqual(launcher.strays(record['id']), [])
        self.assertLess(record['seconds'], 6)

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
                # This test covers stopping a live trainer, including its cleanup.
                # Require fresh evidence even if the previous subtest wrote a PID.
                (self.temporary / 'pid').unlink(missing_ok=True)
                self.readings(reading(), reading(), {'after_start': sample})
                result = self.build(self.target)
                self.assertFalse(result['ok'])
                record = self.detail()
                self.assertEqual(record['gpu_report']['stop'], reason)
                self.assertEqual(record['state'], 'failed')
                if reason == 'external':
                    report = record['gpu_report']
                    self.assertEqual(report['refused_compute'], dict(bytes=100, reason='unattributed'))
                    text = run('run', self.folder, record['id']).stdout
                    self.assertIn('100 bytes', text)
                    self.assertIn('outside the run', text)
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

    def gpu_estimates(self):
        self.edit('recipes/fit-b', lambda doc: doc['run'].update(estimate={'command': ['python', 'train.py']}))
        for ref in ('recipes/fit-a', 'recipes/fit-b'):
            self.edit(ref, lambda doc: doc['run'].update(resources={'gpu': True}))
        self.commit('Declare GPU estimates')
        self.assertTrue(self.build('datasets/numbers')['ok'])

    def test_estimates_refuse_a_late_memory_shortfall_before_launch(self):
        self.gpu_estimates()
        self.readings(reading(), reading(), reading(8999))
        with mock.patch.object(gpu_guard, 'time') as clock, mock.patch.object(launcher, 'run') as start:
            clock.monotonic.return_value = 0.0

            def delayed(*args, **kwargs):
                clock.monotonic.return_value = 1.0

            with mock.patch.object(builds._Build, '_verify_inputs', delayed):
                steps = builds.estimate(self.folder, ['recipes/fit-a', 'recipes/fit-b'])['steps']
            start.assert_not_called()
        self.assertEqual([s['result'] for s in steps], ['failed', 'skipped'])
        self.assertEqual(steps[0]['gpu_report']['stop'], 'capacity')
        self.assertEqual(steps[0]['gpu_report']['min_free_bytes'], 8999 * gpu_guard.MIB)
        self.assertIn('GPU problem', steps[1]['reason'])

    def test_estimate_batch_ends_after_unsafe_reading(self):
        self.gpu_estimates()
        self.readings({'error':'driver'})
        steps = builds.estimate(self.folder, ['recipes/fit-a', 'recipes/fit-b'])['steps']
        self.assertEqual([s['result'] for s in steps], ['failed', 'skipped'])
        self.assertEqual(steps[0]['gpu_report']['stop'], 'driver')
        self.assertIn('GPU problem', steps[1]['reason'])
        self.assertEqual((self.temporary / 'count').read_text(), '1\n')
