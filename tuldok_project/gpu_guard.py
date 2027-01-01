"""Optional, host-owned GPU admission and sampled limits for local builds."""
from contextlib import ExitStack
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import threading
import time

from . import launcher
from .errors import ProjectError

MIB = 1024 ** 2
RESERVE = 'TULDOK_GPU_RESERVE_MIB'
LIMIT = 'TULDOK_GPU_LIMIT_MIB'
BACKGROUND = 'TULDOK_GPU_BACKGROUND_MIB'
IDLE_PCT = 10
TRANSIENT_PCT = 20
EXIT_WAIT_SECONDS = 0.2
TEARDOWN_WAIT_SECONDS = 0.5
TEARDOWN_FOLLOWUP_SECONDS = 1.5
PROBE = Path(__file__).with_name('gpu_probe.py')
TIMEOUT = 2.0
MAX_REPLY = 32768
MAX_OBSERVE_SECONDS = 300
ERRORS = {
    'missing': 'The optional nvidia-ml-py binding is missing from the Tuldok interpreter.',
    'inventory': 'Monitoring requires one physical NVIDIA GPU without MIG and a readable process list.',
    'driver': 'The NVIDIA management query failed. Check device health before retrying.',
    'timeout': 'The NVIDIA management query timed out. Check device health before retrying.',
    'invalid': 'The monitor returned incomplete or invalid GPU data.',
    'external': ('GPU compute could not be attributed to the run or an admitted client. Check current GPU activity. '
                 f'For small desktop clients, review {BACKGROUND} before starting a new run.'),
    'ownership': 'A previously observed job process lost its run identity without a confirmed exit.',
    'background': 'Existing GPU clients exceeded the combined background memory allowance.',
    'idle': (f'Sharing requires GPU utilization to settle at {IDLE_PCT}% or less before launch. '
             f'Missing readings or spikes above {TRANSIENT_PCT}% block sharing.'),
    'capacity': 'The requested GPU memory budget and desktop reserve do not fit in free VRAM.',
    'reserve': 'Free VRAM fell below the desktop reserve.',
    'limit': 'Sampled compute memory exceeded the run budget.',
    'oom': 'The trainer reported CUDA out of memory. Reduce the batch or context before retrying.',
    'cuda': 'The CUDA launch check failed. Review the device and environment before retrying.',
}


def policy():
    """Read only the Tuldok process environment. Never use a project's environment overrides."""
    def mib(name):
        value = os.environ.get(name, '')
        if not re.fullmatch('[1-9][0-9]{0,7}', value):
            raise ProjectError(f'Set {name} to a positive whole number of MiB (up to eight digits).', 'invalid')
        return int(value)

    if not any(name in os.environ for name in (RESERVE, LIMIT, BACKGROUND)):
        return None
    budget = {'reserve_mib': mib(RESERVE), 'limit_mib': mib(LIMIT) if LIMIT in os.environ else None}
    if BACKGROUND in os.environ:
        budget['background_mib'] = mib(BACKGROUND)
    return budget


def advice(budget):
    if not budget:
        return f'GPU memory monitoring is off. Set {RESERVE} on the Tuldok process to reserve desktop headroom.'
    cap = f" or compute memory exceeds {budget['limit_mib']} MiB" if budget['limit_mib'] else ''
    sharing = 'Other compute jobs or missing memory readings block launch.'
    if allowance := budget.get('background_mib'):
        sharing = (f'Allow existing clients of this user up to {allowance} MiB combined at '
                   f'{IDLE_PCT}% GPU utilization or less before launch. For spikes up to {TRANSIENT_PCT}%, '
                   f'require a three-sample mean and final reading at or below {IDLE_PCT}%. '
                   'New outside clients stop the run.')
    return (f"Stop if free GPU memory falls below the desktop reserve of {budget['reserve_mib']} MiB{cap}. "
            f"{sharing} Short spikes can go undetected between samples.")


class Stop(Exception):
    """A failed reading or breached threshold. No further queries for this attempt."""
    def __init__(self, code, *, background=None):
        self.code = code
        self.background = background
        super().__init__('GPU check stopped work. ' + ERRORS[code])


class Probe:
    """One isolated interpreter per monitored command. Never wait indefinitely on a driver call."""

    def __enter__(self):
        try:
            self.child = subprocess.Popen([sys.executable, '-I', '-B', str(PROBE)], cwd='/',
                                          env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'},
                                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, bufsize=0, start_new_session=True)
        except OSError as exc:
            raise Stop('driver') from exc
        return self

    def __exit__(self, *_):
        self.child.stdin.close()
        self.child.stdout.close()
        try:
            self.child.wait(timeout=0.25)
        except subprocess.TimeoutExpired:
            self.child.kill()
            try:
                self.child.wait(timeout=0.25)
            except subprocess.TimeoutExpired:
                # A process blocked in the kernel may outlive even SIGKILL.
                pass

    def read(self):
        deadline = time.monotonic() + TIMEOUT
        raw = bytearray()
        try:
            os.write(self.child.stdin.fileno(), b'.')
            poll = select.poll()
            poll.register(self.child.stdout, select.POLLIN)
            while len(raw) < MAX_REPLY:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not poll.poll(int(remaining * 1000)):
                    raise Stop('timeout')
                chunk = os.read(self.child.stdout.fileno(), MAX_REPLY - len(raw))
                if not chunk:
                    raise Stop('driver')
                raw.extend(chunk)
                if b'\n' in chunk:
                    return checked(json.loads(raw))
        except OSError as exc:
            raise Stop('driver') from exc
        except (ValueError, RecursionError) as exc:
            raise Stop('invalid') from exc
        raise Stop('invalid')


def checked(reading):
    if type(reading) is not dict:
        raise Stop('invalid')
    if 'error' in reading:
        code = reading['error']
        raise Stop(code if code in ('missing', 'inventory', 'driver') else 'invalid')
    total, free, utilization, compute = (reading.get(k) for k in ('total', 'free', 'utilization', 'compute'))
    if (type(total) is not int or not 0 < total < 2**60 or type(free) is not int or not 0 <= free <= total
            or (utilization is not None and (type(utilization) is not int or not 0 <= utilization <= 100))
            or type(compute) is not list or len(compute) > 512):
        raise Stop('invalid')
    seen = set()
    for pair in compute:
        if type(pair) is not list or len(pair) != 2:
            raise Stop('invalid')
        pid, used = pair
        if (type(pid) is not int or not 0 < pid < 2**31 or pid in seen
                or type(used) is not int or not 0 <= used <= total):
            raise Stop('invalid')
        seen.add(pid)
    return total, free, utilization, compute


class _StatusProbe(Probe):
    """Keep only aggregate measurements, including readings that fail admission."""
    def __init__(self, samples):
        self.samples = samples

    def read(self):
        total, free, utilization, compute = super().read()
        self.samples.append(dict(total_bytes=total, free_bytes=free, utilization_pct=utilization,
                                 client_bytes=sum(used for _, used in compute)))
        return total, free, utilization, compute


def _observe(report, seconds, monitor):
    """Keep the first client identities and release the project slot between checks."""
    from . import builds

    samples = report['samples']
    window = report['observation'] = dict(requested_seconds=seconds, elapsed_seconds=0.0,
                                          checks_passed=0, readings=0, min_free_bytes=None, peak_client_bytes=None)
    started = None
    probe = None
    with ExitStack() as stack:
        while True:
            samples.clear()
            try:
                with builds.gpu_slot(True):
                    if probe is None:
                        probe = stack.enter_context(_StatusProbe(samples))
                    monitor.sample(probe, running=False)
            finally:
                for sample in samples:
                    window['readings'] += 1
                    free, used = sample['free_bytes'], sample['client_bytes']
                    if window['min_free_bytes'] is None or free < window['min_free_bytes']:
                        window['min_free_bytes'] = free
                    window['peak_client_bytes'] = max(window['peak_client_bytes'] or 0, used)
                if started is not None:
                    window['elapsed_seconds'] = time.monotonic() - started
            window['checks_passed'] += 1
            if started is None:
                started = time.monotonic()
            remaining = seconds - window['elapsed_seconds']
            if remaining <= 0:
                return
            time.sleep(min(0.5, remaining))


def _admission_refusal(allocation):
    reason = allocation['reason']
    amount = f"{allocation['bytes']:,} bytes"
    if reason == 'disabled':
        return (f'GPU sharing is off. A compute client used {amount}. Wait for other work to finish. '
                f'For a small desktop client, review {BACKGROUND} before another check.')
    detail = {
        'new': 'A GPU client appeared after the first reading. The allowance covers existing clients only.',
        'replaced': 'A GPU client start time changed during the check.',
        'owner': 'A GPU client belongs to another user.',
        'unavailable': 'The monitor could not verify a GPU client.',
        'exited': 'A GPU client exited during the check.',
    }[reason]
    return f'{detail} The driver reported {amount} for that client. Wait for GPU activity to settle and check again.'


def status(*, observe_seconds=None):
    """Check host admission now, optionally repeating after a pass. Never run CUDA."""
    report = _admission_status(observe_seconds)
    # Interpret only a completed reading. A busy slot or failed probe
    # can leave earlier samples that are unsafe to use as a budget.
    if report['status'] in ('passed', 'background', 'external', 'idle', 'capacity', 'reserve'):
        samples = report['samples']
        free = (report['observation']['min_free_bytes'] if 'observation' in report
                else min(row['free_bytes'] for row in samples))
        policy = report['policy']
        reserve = policy['reserve_mib'] * MIB
        required = reserve + (policy['limit_mib'] or 0) * MIB
        report['memory_check'] = dict(
            min_free_bytes=free, required_free_bytes=required, shortfall_bytes=max(0, required - free),
            available_budget_mib=max(0, free - reserve) // MIB,
            exceeds_total=required > samples[-1]['total_bytes'])
    return report


def _admission_status(observe_seconds):
    from . import builds, local

    if observe_seconds is not None and (type(observe_seconds) is not int or
                                        not 1 <= observe_seconds <= MAX_OBSERVE_SECONDS):
        raise ProjectError(f'Choose a whole observation period from 1 to {MAX_OBSERVE_SECONDS} seconds.', 'invalid')
    report = dict(format='tuldok_gpu_status_v1', policy=None, samples=[])
    try:
        budget = policy()
    except ProjectError as error:
        return dict(report, status='invalid-policy', message=str(error))
    if budget is None:
        return dict(report, status='disabled', message=advice(None))
    report['policy'] = budget
    monitor = Monitor(budget, None)
    try:
        if observe_seconds is not None:
            _observe(report, observe_seconds, monitor)
        else:
            with builds.gpu_slot(True), _StatusProbe(report['samples']) as probe:
                monitor.sample(probe, running=False)
    except Stop as error:
        if error.code == 'background' and error.background:
            largest = error.background['largest_client_bytes']
            detail = ('One client alone exceeds the background allowance.'
                      if largest > budget['background_mib'] * MIB else
                      'Each client fits individually, but their combined use exceeds the background allowance.')
            return dict(report, status=error.code, background_check=error.background,
                        message=detail + ' Wait for other GPU work to finish and check again.')
        if error.code == 'external' and (allocation := monitor.report.get('refused_compute')):
            return dict(report, status=error.code, message=_admission_refusal(allocation), refused_compute=allocation)
        return dict(report, status=error.code, message=ERRORS[error.code])
    except ProjectError as error:
        return dict(report, status=error.code, message=str(error))
    except (OSError, local.SettingsError):
        return dict(report, status='unavailable', message='Check the project home and GPU lock permissions.')
    return dict(report, status='passed', message='GPU policy passed at this check. Launch checks again.')


def check_available():
    """Admit a CUDA environment check under the same slot as training."""
    budget = policy()
    if budget:
        try:
            with Probe() as probe:
                Monitor(budget, None).sample(probe, running=False)
        except Stop as error:
            raise ProjectError(str(error), 'not-ready') from error


class _TrainerExit:
    """Keep one validated PID descriptor across supervision ticks, never a reusable PID."""

    def __init__(self):
        self.descriptor = None

    def hold(self, descriptor, poller, deadline):
        if self.descriptor is not None:
            raise Stop('ownership')
        self.descriptor = descriptor
        self.poller = poller
        self.deadline = deadline

    def close(self):
        if self.descriptor is not None:
            os.close(self.descriptor)
            self.descriptor = None

    def check(self, *, final=False):
        if self.descriptor is None:
            return
        events = self.poller.poll(0)
        if any(flags & select.POLLIN for _, flags in events):
            self.close()
        elif events or final or time.monotonic() >= self.deadline:
            raise Stop('ownership')


def _wait_or_watch_exit(pid, start, deadline, *, watch=None):
    """Require exit now or transfer the still-open descriptor to a final check."""
    try:
        descriptor = os.pidfd_open(pid)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    try:
        status = launcher.process_status(pid)
        if not status or status[0] != start:
            return False
        exited = select.poll()
        exited.register(descriptor, select.POLLIN)
        remaining = max(0, int((deadline - time.monotonic()) * 1000))
        events = exited.poll(remaining)
        if any(flags & select.POLLIN for _, flags in events):
            return True
        if not events and watch is not None and launcher.last_thread_exiting(pid, start):
            watch.hold(descriptor, exited, deadline + TEARDOWN_FOLLOWUP_SECONDS)
            descriptor = None  # ownership moved to the supervisor
            return True
        return False
    finally:
        if descriptor is not None:
            os.close(descriptor)


class Monitor:
    """Only fixed-size aggregates leave the monitor. Process IDs stay private."""

    def __init__(self, budget, run_id):
        self.run_id = run_id
        self.cancel_path = None
        self.background = None
        self.jobs = {}
        self.report = dict(format='tuldok_gpu_v1', policy=budget, samples=0, total_bytes=None,
                           initial_free_bytes=None, min_free_bytes=None, peak_compute_bytes=None,
                           peak_utilization_pct=None, stop=None)
        if budget.get('background_mib'):
            self.report['peak_background_bytes'] = None

    def _external(self, used, reason):
        # The triggering driver row is neither a training nor a background peak.
        self.report['refused_compute'] = dict(bytes=used, reason=reason)
        return Stop('external')

    def _job_memory(self, compute, running):
        """Pin small clients on first admission. Never enroll a process after launch."""
        allowance = self.report['policy'].get('background_mib')
        clients = {}
        jobs = {}
        pending = []
        background_bytes = 0
        job_bytes = None
        for pid, used in compute:
            known = self.background is not None and pid in self.background
            if running and not known:
                status = launcher.process_status(pid)
                if launcher.carries_run(pid, self.run_id):
                    if status and not status[1]:
                        jobs[pid] = status[0]
                elif pid not in self.jobs:
                    reason = 'unavailable' if not status else 'exited' if status[1] else 'unattributed'
                    raise self._external(used, reason)
                elif status and status[0] != self.jobs[pid]:
                    raise Stop('ownership')
                else:
                    pending.append((pid, self.jobs[pid]))
                # Count a final delayed reading once, without carrying the PID forward.
                job_bytes = (job_bytes or 0) + used
                continue
            if not allowance:
                raise self._external(used, 'disabled')
            if not known and self.background is not None:
                raise self._external(used, 'new')
            try:
                owner = os.stat(f'/proc/{pid}').st_uid
            except OSError as error:
                raise self._external(used, 'unavailable') from error
            status = launcher.process_status(pid)
            if owner != os.getuid():
                raise self._external(used, 'owner')
            if not status or status[1]:
                raise self._external(used, 'exited' if status else 'unavailable')
            if known and self.background[pid] != status[0]:
                raise self._external(used, 'replaced')
            clients[pid] = status[0]
            background_bytes += used
        self.jobs = jobs
        if allowance:
            peak = self.report['peak_background_bytes'] or 0
            self.report['peak_background_bytes'] = max(peak, background_bytes)
            if background_bytes > allowance * MIB:
                if running:
                    raise Stop('background')
                # Before launch every verified compute row is a background client.
                summary = dict(client_count=len(clients), largest_client_bytes=max(used for _, used in compute),
                               excess_bytes=background_bytes - allowance * MIB)
                raise Stop('background', background=summary)
            self.background = clients
        return job_bytes, pending

    def sample(self, probe, *, running):
        utilization = self._sample(probe, running)
        if running or not self.background:
            return
        # Device-wide utilization also includes desktop redraws. Only extend
        # admission for a modest spike, with all safety checks still active.
        if utilization is None or utilization > TRANSIENT_PCT:
            raise Stop('idle')
        if utilization <= IDLE_PCT:
            return
        total = utilization
        for _ in range(2):
            time.sleep(0.5)
            utilization = self._sample(probe, running=False)
            if utilization is None or utilization > TRANSIENT_PCT:
                raise Stop('idle')
            total += utilization
        if total > 3 * IDLE_PCT or utilization > IDLE_PCT:
            raise Stop('idle')

    def _sample(self, probe, running, *, watch=None):
        total, free, utilization, compute = probe.read()
        report = self.report
        if report['total_bytes'] is None:
            report.update(total_bytes=total, initial_free_bytes=free, min_free_bytes=free)
        if total != report['total_bytes']:
            raise Stop('invalid')
        report['min_free_bytes'] = min(report['min_free_bytes'], free)
        job_bytes, pending = self._job_memory(compute, running)
        if running:
            report['samples'] += 1
            if job_bytes is not None:
                report['peak_compute_bytes'] = max(report['peak_compute_bytes'] or 0, job_bytes)
            if utilization is not None:
                report['peak_utilization_pct'] = max(report['peak_utilization_pct'] or 0, utilization)
        reserve = report['policy']['reserve_mib'] * MIB
        limit = (report['policy']['limit_mib'] or 0) * MIB
        if free < reserve:
            raise Stop('reserve')
        if not running and free < reserve + limit:
            raise Stop('capacity')
        if limit and (report['peak_compute_bytes'] or 0) > limit:
            raise Stop('limit')
        if pending:
            # One shared deadline. A slow exit must not extend the wait for a live worker.
            began = time.monotonic()
            cancelling = self.cancel_path is not None and os.path.lexists(self.cancel_path)
            teardown = cancelling or all(launcher.last_thread_exiting(pid, start) for pid, start in pending)
            deadline = began + (TEARDOWN_WAIT_SECONDS if teardown else EXIT_WAIT_SECONDS)
            if cancelling or not teardown or len(pending) != 1:
                watch = None
            for pid, start in pending:
                if not _wait_or_watch_exit(pid, start, deadline, watch=watch):
                    raise Stop('ownership')
        return utilization

    def verify_inputs(self, probe, verify):
        """Keep sampling during long project reads. Never share an active probe with the launcher."""
        from concurrent.futures import ThreadPoolExecutor

        def watch(done, due):
            while True:
                finished = done.wait(max(0, due - time.monotonic()))
                if finished and time.monotonic() < due:
                    return True
                # If the worker woke late, take the overdue reading even if
                # the project is now closed. A late reading requires a new check.
                self.sample(probe, running=False)
                if done.is_set():
                    return False  # Input checks finished during a blocking device query.
                due = time.monotonic() + launcher.WATCH_INTERVAL

        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='gpu-admission') as worker:
            for _ in range(2):
                done = threading.Event()
                reading = worker.submit(watch, done, time.monotonic() + launcher.WATCH_INTERVAL)
                try:
                    verify()
                finally:
                    done.set()
                    # A simultaneous input error must not mask a failed GPU
                    # check and let the next estimate proceed on this device.
                    safe_to_launch = reading.result()
                if safe_to_launch:
                    return
        raise ProjectError('GPU checks repeatedly overlapped the end of input verification. '
                           'Check device responsiveness and retry the build.', 'stale')

    def run(self, probe, arguments):
        self.cancel_path = os.path.join(arguments['directory'], launcher.CANCEL_FILE)

        watch = _TrainerExit()

        def tick(elapsed):
            try:
                self._sample(probe, running=True, watch=watch)
                watch.check()
            except Stop as stop:
                self.report['stop'] = stop.code
                return launcher.STOP
            if observe := arguments.get('on_tick'):
                return observe(elapsed)

        try:
            outcome = launcher.run(**dict(arguments, on_tick=tick))
            if not self.report['stop']:
                try:
                    watch.check(final=True)
                except Stop as stop:
                    self.report['stop'] = stop.code
        finally:
            watch.close()
        if outcome.state == 'cancelled' and os.path.lexists(self.cancel_path):
            return outcome
        if self.report['stop'] and outcome.state != 'unknown':
            return replace(outcome, state='failed', problem=str(Stop(self.report['stop'])))
        return outcome


def reported_oom(directory):
    """A diagnostic hint only. A host allocation failure or SIGKILL alone cannot identify CUDA OOM."""
    try:
        tail = launcher.progress(directory)['stderr'].lower()
    except (OSError, ValueError):
        return False
    return any(message in tail for message in ('cuda out of memory', 'cuda error: out of memory',
                                                'torch.cuda.outofmemoryerror', 'cuda_error_out_of_memory'))
