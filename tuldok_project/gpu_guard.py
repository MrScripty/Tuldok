"""Optional, host-owned GPU admission and sampled limits for local builds."""
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import time

from . import launcher
from .errors import ProjectError

MIB = 1024 ** 2
RESERVE = 'TULDOK_GPU_RESERVE_MIB'
LIMIT = 'TULDOK_GPU_LIMIT_MIB'
PROBE = Path(__file__).with_name('gpu_probe.py')
TIMEOUT = 2.0
MAX_REPLY = 32768
ERRORS = {
    'missing': 'The optional nvidia-ml-py binding is missing from the Tuldok interpreter.',
    'inventory': 'Monitoring requires one physical NVIDIA GPU without MIG and a readable process list.',
    'driver': 'The NVIDIA management query failed. Check device health before retrying.',
    'timeout': 'The NVIDIA management query timed out. Check device health before retrying.',
    'invalid': 'The monitor returned incomplete or invalid GPU data.',
    'external': 'Another compute process is using the GPU. Wait for it to finish.',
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

    if RESERVE not in os.environ and LIMIT not in os.environ:
        return None
    return {'reserve_mib': mib(RESERVE), 'limit_mib': mib(LIMIT) if LIMIT in os.environ else None}


def advice(budget):
    if not budget:
        return f'GPU memory monitoring is off. Set {RESERVE} on the Tuldok process to reserve desktop headroom.'
    cap = f" or compute memory exceeds {budget['limit_mib']} MiB" if budget['limit_mib'] else ''
    return (f"Stop if free GPU memory falls below the desktop reserve of {budget['reserve_mib']} MiB{cap}. "
            "Other compute jobs or missing memory readings block launch. "
            "Short spikes can go undetected between samples.")


class Stop(Exception):
    """A failed reading or breached threshold. No further queries for this attempt."""
    def __init__(self, code):
        self.code = code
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


def check_available():
    """Admit a CUDA environment check under the same slot as training."""
    budget = policy()
    if budget:
        try:
            with Probe() as probe:
                Monitor(budget, None).sample(probe, running=False)
        except Stop as error:
            raise ProjectError(str(error), 'not-ready') from error


class Monitor:
    """Only fixed-size aggregates leave the monitor. Process IDs stay private."""

    def __init__(self, budget, run_id):
        self.run_id = run_id
        self.report = dict(format='tuldok_gpu_v1', policy=budget, samples=0, total_bytes=None,
                           initial_free_bytes=None, min_free_bytes=None, peak_compute_bytes=None,
                           peak_utilization_pct=None, stop=None)

    def sample(self, probe, *, running):
        total, free, utilization, compute = probe.read()
        report = self.report
        if report['total_bytes'] is None:
            report.update(total_bytes=total, initial_free_bytes=free, min_free_bytes=free)
        if total != report['total_bytes']:
            raise Stop('invalid')
        report['min_free_bytes'] = min(report['min_free_bytes'], free)
        if compute and (not running or any(not launcher.carries_run(pid, self.run_id) for pid, _ in compute)):
            raise Stop('external')
        if running:
            report['samples'] += 1
            if compute:
                report['peak_compute_bytes'] = max(report['peak_compute_bytes'] or 0, sum(v for _, v in compute))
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

    def run(self, probe, arguments):
        def tick(_elapsed):
            try:
                self.sample(probe, running=True)
            except Stop as stop:
                self.report['stop'] = stop.code
                return launcher.STOP

        outcome = launcher.run(**arguments, on_tick=tick)
        if outcome.state == 'cancelled' and os.path.lexists(os.path.join(arguments['directory'], launcher.CANCEL_FILE)):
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
