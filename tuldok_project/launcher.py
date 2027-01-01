"""Run one build command and stay with it until every process it started is gone.

Owns section 3 of docs/plans/definition-first-projects/spec-m6.md. run() does
not start the command itself: it writes the run's description to a private
file in the run directory and starts a custodian, `python -m
tuldok_project.launcher <file>`, then waits for it and reads
<directory>/outcome.json. The custodian is a child subreaper, so every child
it ever has belongs to the run and it reaps them all; this keeps orphans,
zombies and waitpid() out of the calling process, which may have children and
threads of its own. The custodian starts the command in a new session with
PR_SET_PDEATHSIG set to SIGKILL and TULDOK_RUN_ID=<run id> in its environment,
watches the wall-time limit, the disk limit and the run directory's cancel
file, stops the run when one of them (or SIGINT or SIGTERM to the custodian)
asks for it, and then sweeps: every process of this user whose environment
carries the run id, every process still in the command's process group or
session, and every child of the custodian is killed and reaped. The custodian
itself has PR_SET_PDEATHSIG set to SIGTERM, so a run whose caller dies is
stopped and swept. strays() and stop_strays() do the sweep alone for a run
whose custodian is gone. progress() reads the bounded tail of a run's two logs
and its latest tuldok_progress_v1 line. Linux only.
"""
from contextlib import nullcontext
import ctypes
from dataclasses import asdict, dataclass, fields
import errno
import json
import math
import os
import re
import select
import signal
import stat
import subprocess
import sys
import threading
import time

from . import _file_events, run_limits, usage
from .run_states import LAUNCH_OUTCOMES as STATES

WATCH_INTERVAL = 0.5     # seconds between parent ticks and adopted child scans
CANCEL_INTERVAL = WATCH_INTERVAL
FAST_CANCEL_INTERVAL = 0.05  # trials with a possible early stop
DISK_INTERVAL = 5.0      # seconds between measurements of the run directory
INTERRUPT_WAIT = 10.0    # maximum cooperative checkpoint wait after a foreground SIGINT
STOP_GRACE = 10.0        # seconds between SIGTERM and SIGKILL when a run is stopped
SWEEP_LIMIT = 10.0       # seconds the final sweep may take before the run is unknown
SWEEP_PAUSE = 0.05       # seconds between rounds of a sweep or a stop
LOG_TAIL = 8192          # bytes read from the end of each log by progress()
EVENT_LINE_LIMIT = 4096  # longer stdout lines are never progress events

RUN_ID_VARIABLE = 'TULDOK_RUN_ID'
STOP = object()  # An on_tick request to stop through the custodian and collect its exit report.
CANCEL_FILE = 'cancel'
DESCRIPTION_FILE = 'custodian.json'
OUTCOME_FILE = 'outcome.json'
LOGS = ('stdout', 'stderr')

PR_SET_PDEATHSIG = 1
PR_SET_CHILD_SUBREAPER = 36

_TIMING = ('WATCH_INTERVAL', 'CANCEL_INTERVAL', 'DISK_INTERVAL', 'STOP_GRACE', 'SWEEP_LIMIT', 'SWEEP_PAUSE')
_STOP_SIGNALS = {signal.SIGINT, signal.SIGTERM}
_DESCRIPTION_LIMIT = 16 * 1024 * 1024
_OUTCOME_LIMIT = 64 * 1024
_OUTCOME_NO_SPACE = 4  # custodian exit status, independent of the trainer's exit status
_RUN_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}')
_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}')
_CONTROL = re.compile('[\x00-\x08\x0b-\x1f\x7f-\x9f]')


class CancelledBeforeLaunch(Exception):
    """The builder saw an immediate stop request before starting the command."""


def check_cancel(path):
    if path and os.path.lexists(path):
        raise CancelledBeforeLaunch()


@dataclass(frozen=True)
class Outcome:
    """How a run ended. exit_status is the command's return code (negative for
    a signal), or None if unknown or never started; strays counts the processes the
    final sweep had to kill; bytes is the run directory's size; problem explains
    an unknown outcome or gives a diagnostic hint for a failed command."""
    state: str
    exit_status: int | None
    seconds: float
    strays: int
    bytes: int
    problem: str | None = None


# --- prctl ------------------------------------------------------------------

_libc = None


def _prctl(option, argument):
    global _libc
    if _libc is None:
        _libc = ctypes.CDLL(None, use_errno=True)
        _libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                                ctypes.c_ulong, ctypes.c_ulong]
        _libc.prctl.restype = ctypes.c_int
    if _libc.prctl(option, argument, 0, 0, 0) != 0:
        number = ctypes.get_errno()
        raise OSError(number, f'prctl({option}) failed: {os.strerror(number)}')


def _child_setup(parent):
    """Runs in the command between fork and exec: die with the custodian."""
    def setup():
        _prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
        if os.getppid() != parent:  # the custodian died before prctl took effect
            os.kill(os.getpid(), signal.SIGKILL)
    return setup


# --- /proc --------------------------------------------------------------------

def _proc_file(pid, name):
    # A sweep reads every process of the machine: without the buffers of open() this takes half the time.
    descriptor = os.open(f'/proc/{pid}/{name}', os.O_RDONLY | os.O_CLOEXEC)
    try:
        chunks = []
        while chunk := os.read(descriptor, 65536):
            chunks.append(chunk)
        return b''.join(chunks)
    finally:
        os.close(descriptor)


def _stat_fields(pid):
    data = _proc_file(pid, 'stat')
    return data[data.rindex(b')') + 2:].split()


def process_status(pid):
    """Return (start ticks since boot, exited) or None when /proc cannot tell.

    Fields 20 and 22 count threads and identify the start of this process.
    A zombie thread group leader can still have live worker threads.
    """
    try:
        fields = _stat_fields(pid)
        return int(fields[19]), fields[0] in (b'Z', b'X') and int(fields[17]) == 1
    except (OSError, ValueError, IndexError):
        return None


def last_thread_exiting(pid, start):
    """A Linux teardown hint for the GPU wait budget. Never proof of exit."""
    try:
        # /proc/PID/stat fields 9 (flags), 20 (threads), 22 (start time).
        # PF_EXITING in linux/sched.h refers to the leader alone.
        fields = _stat_fields(pid)
        return int(fields[19]) == start and int(fields[17]) == 1 and bool(int(fields[6]) & 0x00000004)
    except (OSError, ValueError, IndexError):
        return False


def owner_start_ticks():
    status = process_status(os.getpid())
    return status[0] if status else None


def _stat(pid):
    """(state, ppid, pgrp, session) of a process, or None when it is gone."""
    try:
        fields_ = _stat_fields(pid)
        return fields_[0].decode('ascii'), int(fields_[1]), int(fields_[2]), int(fields_[3])
    except (OSError, ValueError, IndexError):
        return None


def _carries(pid, needle, uid):
    """Whether a live process of this user has exactly needle among its environment entries."""
    try:
        if os.stat(f'/proc/{pid}').st_uid != uid:
            return False
        return needle in _proc_file(pid, 'environ').split(b'\0')
    except OSError:  # not ours, or gone between listing and reading
        return False


def _pids():
    try:
        names = os.listdir('/proc')
    except OSError:
        return []
    return [int(name) for name in names if name.isdigit()]


def carries_run(pid, run_id):
    """Whether the process reports this launcher's run ID for the current user."""
    _check_run_id(run_id)
    return _carries(pid, f'{RUN_ID_VARIABLE}={run_id}'.encode(), os.getuid())


def _check_run_id(run_id):
    if type(run_id) is not str or not _RUN_ID.fullmatch(run_id):
        raise ValueError('A run id is 1 to 128 letters, digits, ".", "_" or "-", starting with a letter or digit.')


class _Sweeper:
    """Finds, signals and (in the custodian) reaps the processes of one run.

    A process belongs to the run when its environment carries the run id. In
    the custodian (leader given) it also belongs when it is in the leader's
    process group or session, which is safe because the leader is held
    unreaped until the sweep is over so those ids cannot be reused, and when
    it is a child of the custodian, since the custodian has no other children.
    """

    def __init__(self, run_id, leader=None):
        self.run_id = run_id
        self.needle = f'{RUN_ID_VARIABLE}={run_id}'.encode()
        self.custodian = leader is not None
        self.leader = leader
        self.me = os.getpid()
        self.uid = os.getuid()

    def _member(self, pid, info):
        if self.custodian and (info[1] == self.me or (
                self.leader is not None and self.leader in (info[2], info[3]))):
            return True
        return _carries(pid, self.needle, self.uid)

    def scan(self, *, children_only=False):
        """Live members other than the leader; in the custodian, zombie children are reaped on the way."""
        alive = []
        for pid in _pids():
            if pid in (self.me, self.leader):
                continue
            info = _stat(pid)
            if info is None or (children_only and info[1] != self.me):
                continue
            if info[0] in 'ZX':
                if self.custodian and info[1] == self.me:
                    _reap(pid)
                continue
            if self._member(pid, info):
                alive.append(pid)
        return alive

    def signal(self, pid, signum):
        """Signal pid through a pidfd after checking, on that pidfd, that it is still a member."""
        try:
            descriptor = os.pidfd_open(pid)
        except (ProcessLookupError, PermissionError):
            return False
        try:
            info = _stat(pid)
            if info is None or info[0] in 'ZX' or not self._member(pid, info):
                return False
            signal.pidfd_send_signal(descriptor, signum)
            return True
        except (ProcessLookupError, PermissionError):
            return False
        finally:
            os.close(descriptor)

    def sweep(self, limit, *, children_only=False):
        """Kill members until none is alive or limit seconds pass: (killed pids, survivors)."""
        deadline = time.monotonic() + limit
        killed = set()
        while True:
            alive = self.scan(children_only=children_only)
            if not alive or time.monotonic() >= deadline:
                return killed, alive
            for pid in alive:
                if self.signal(pid, signal.SIGKILL):
                    killed.add(pid)
            time.sleep(SWEEP_PAUSE)


def _reap(pid):
    try:
        os.waitpid(pid, os.WNOHANG)
    except ChildProcessError:
        pass


def strays(run_id):
    """Pids of live processes of this user whose environment carries TULDOK_RUN_ID=<run_id>."""
    _check_run_id(run_id)
    # A read-only lookup has no process group or children to reap. Only
    # inspect process state for matching labels, then recheck membership
    # after the state read in case the process has exited or been replaced.
    sweep = _Sweeper(run_id)
    matches = []
    for pid in _pids():
        if pid == sweep.me or not _carries(pid, sweep.needle, sweep.uid):
            continue
        info = _stat(pid)
        if info is not None and info[0] not in 'ZX' and _carries(pid, sweep.needle, sweep.uid):
            matches.append(pid)
    return sorted(matches)


def stop_strays(run_id):
    """Kill every stray of a run whose custodian is gone, for up to SWEEP_LIMIT seconds.

    Returns {'killed': number of processes signalled, 'remaining': pids still alive}.
    Never reaps: a stray that is the caller's own child is left for the caller to wait on.
    """
    _check_run_id(run_id)
    killed, remaining = _Sweeper(run_id).sweep(SWEEP_LIMIT)
    return {'killed': len(killed), 'remaining': sorted(remaining)}


# --- files --------------------------------------------------------------------

def _directory_size(path):
    """Total size of the regular files under path, not following links; tolerant of churn."""
    total = 0
    pending = [path]
    while pending:
        try:
            entries = os.scandir(pending.pop())
        except OSError:
            continue
        with entries:
            while True:
                try:
                    entry = next(entries)
                except (StopIteration, OSError):
                    break
                try:
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                except OSError:
                    continue
    return total


def _unlink(path):
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def _write_new(path, data, mode):
    """Write a new file without following links; it must not exist."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, mode)
    try:
        os.fchmod(descriptor, mode)
        view = memoryview(data)
        while view:
            view = view[os.write(descriptor, view):]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _read_json(path, limit, *, dir_fd=None):
    """A JSON value from a regular file of at most limit bytes, not following links."""
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=dir_fd)
    try:
        status = os.fstat(descriptor)
        if not stat.S_ISREG(status.st_mode) or status.st_size > limit:
            raise ValueError(f'{path} is not a regular file of at most {limit} bytes.')
        chunks = []
        while chunk := os.read(descriptor, limit + 1 - sum(map(len, chunks))):
            chunks.append(chunk)
            if sum(map(len, chunks)) > limit:
                raise ValueError(f'{path} is over {limit} bytes.')
    finally:
        os.close(descriptor)
    return _decode_json(b''.join(chunks))


def _check_arguments(argv, env, run_id, directory, limits):
    if type(argv) not in (list, tuple) or not argv or any(type(part) is not str for part in argv):
        raise ValueError('argv must be a non-empty list of strings.')
    if not isinstance(env, dict) or any(type(key) is not str or type(value) is not str
                                        or not key or '=' in key for key, value in env.items()):
        raise ValueError('env must map variable names to strings.')
    _check_run_id(run_id)
    if not os.path.isdir(directory):
        raise ValueError(f'The run directory {directory} does not exist.')
    if not isinstance(limits, dict) or set(limits) - {run_limits.CHECKPOINT_MARGIN} != {'wall_seconds', 'disk_bytes'}:
        raise ValueError('Expected wall_seconds, disk_bytes and an optional checkpoint stop margin.')
    wall, disk = limits['wall_seconds'], limits['disk_bytes']
    if type(wall) not in (int, float) or not math.isfinite(wall) or wall <= 0:
        raise ValueError('wall_seconds must be a positive number.')
    if type(disk) is not int or disk < 0:
        raise ValueError('disk_bytes must be a non-negative integer.')
    if run_limits.CHECKPOINT_MARGIN in limits:
        from tuldok_log import checkpoint_stop
        margin = limits[run_limits.CHECKPOINT_MARGIN]
        if (type(margin) not in (int, float) or not 1 <= margin < wall
                or env.get(checkpoint_stop.VARIABLE) != os.fspath(directory)):
            raise ValueError('Choose a registered checkpoint stop directory and a margin within the wall limit.')


# --- the caller's side ----------------------------------------------------------

def run(argv, *, cwd, env, run_id, directory, limits, on_tick=None, reservation_fd=None, fast_cancel=False,
        checkpoint_on_interrupt=False):
    """Run argv under a custodian until it and every process it started are gone.

    env is the command's whole environment; TULDOK_RUN_ID is added. Standard
    output and error are appended to <directory>/stdout.log and stderr.log.
    on_tick(elapsed_seconds) is called about every WATCH_INTERVAL. Returning
    STOP requests cancellation once and collects the custodian's outcome. Called from
    the main thread, SIGINT and SIGTERM received by this process are forwarded
    to the custodian, which cancels the run, and the previous handlers are
    restored before returning. Called from another thread, nothing is
    installed: those signals keep their existing handlers, and the custodian
    still stops the run if this process dies. An exception from on_tick stops
    the run, waits for the custodian to sweep it, and is then raised. Problems
    the custodian meets before the command runs (prctl refused, the program
    not found) are raised here; a custodian that ends without an outcome gives
    'unknown' after stop_strays(run_id).

    If supplied, the custodian holds a copy of the caller's GPU reservation
    until cleanup ends, even if the caller dies. The command cannot inherit it.
    checkpoint_on_interrupt lets a registered trainer save on the first
    forwarded SIGINT. Other cancellation and hard limits still apply.
    fast_cancel shortens the custodian's cancel and wall time checks only.
    """
    _check_arguments(argv, env, run_id, directory, limits)
    if checkpoint_on_interrupt:
        from tuldok_log import checkpoint_stop
        if checkpoint_on_interrupt is not True or env.get(checkpoint_stop.VARIABLE) != os.fspath(directory):
            raise ValueError('Choose a checkpoint stop directory for checkpoint on interrupt.')
    directory = os.path.abspath(directory)
    description_path = os.path.join(directory, DESCRIPTION_FILE)
    outcome_path = os.path.join(directory, OUTCOME_FILE)
    _unlink(description_path)
    _unlink(outcome_path)
    _write_description(description_path, argv, cwd, env, run_id, directory, limits, fast_cancel=fast_cancel,
                       checkpoint_on_interrupt=checkpoint_on_interrupt)
    started = time.monotonic()
    target = {'pid': None, 'pending': []}
    try:
        previous = _install_forwarding(target)
        try:
            custodian = _start_custodian(description_path, reservation_fd)
            target['pid'] = custodian.pid
            for signum in target['pending']:
                os.kill(custodian.pid, signum)
            try:
                with usage.stage('command'):
                    _wait(custodian, started, on_tick)
            except BaseException:
                _abandon(custodian, run_id)
                raise
        finally:
            _restore_handlers(previous)
    finally:
        _unlink(description_path)
    return _read_outcome(outcome_path, custodian.returncode, run_id, directory, started)


def _write_description(path, argv, cwd, env, run_id, directory, limits, *, fast_cancel=False,
                       checkpoint_on_interrupt=False):
    description = {
        'argv': list(argv), 'cwd': os.path.abspath(cwd), 'env': dict(env), 'run_id': run_id,
        'directory': os.path.abspath(directory), 'limits': dict(limits), 'parent': os.getpid(),
        'timing': {name: globals()[name] for name in _TIMING}}
    if checkpoint_on_interrupt:
        description['checkpoint_on_interrupt'] = True
    if fast_cancel:
        description['timing']['CANCEL_INTERVAL'] = FAST_CANCEL_INTERVAL
        description['fast_cancel'] = True
    _write_new(path, json.dumps(description).encode(), 0o600)


def _start_custodian(description_path, reservation_fd):
    # Pass both locks through shutdown. Direct callers may supply one descriptor.
    if isinstance(reservation_fd, tuple):
        pass_fds = reservation_fd
    else:
        pass_fds = () if reservation_fd is None else (reservation_fd,)
    package_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = {'PYTHONPATH': package_parent, 'PYTHONDONTWRITEBYTECODE': '1'}
    # Blocked here, SIGINT and SIGTERM stay blocked in the custodian until its
    # handlers are in place, so a forwarded signal is never lost at startup.
    before = signal.pthread_sigmask(signal.SIG_BLOCK, _STOP_SIGNALS)
    try:
        return subprocess.Popen(
            [sys.executable, '-P', '-s', '-m', 'tuldok_project.launcher', description_path],
            cwd='/', env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            start_new_session=True, close_fds=True,
            pass_fds=pass_fds)
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, before)


def _install_forwarding(target):
    """Forward SIGINT and SIGTERM to the custodian while a run is in progress; main thread only."""
    if threading.current_thread() is not threading.main_thread():
        return {}

    def forward(signum, frame):
        if target['pid'] is None:
            target['pending'].append(signum)
        else:
            try:
                os.kill(target['pid'], signum)
            except ProcessLookupError:
                pass
    previous = {}
    try:
        for signum in sorted(_STOP_SIGNALS):
            before = signal.getsignal(signum)
            if before is None:  # installed outside Python; cannot be restored, so left alone
                continue
            signal.signal(signum, forward)
            previous[signum] = before
    except BaseException:
        _restore_handlers(previous)
        raise
    return previous


def _restore_handlers(previous):
    for signum, handler in previous.items():
        signal.signal(signum, handler)


def _wait(custodian, started, on_tick):
    # Popen.wait(timeout) polls with sleeps that grow to 50 ms; the pidfd tells the moment the custodian ends.
    exited = select.poll()
    pidfd = os.pidfd_open(custodian.pid)    # not reaped yet, so the pid is still its own
    try:
        exited.register(pidfd, select.POLLIN)
        while not _leader_exited(exited, WATCH_INTERVAL):
            if on_tick is not None and on_tick(time.monotonic() - started) is STOP:
                custodian.send_signal(signal.SIGTERM)
                on_tick = None
    finally:
        os.close(pidfd)
    custodian.wait()


def _abandon(custodian, run_id):
    """Ask the custodian to stop the run and wait for its sweep; kill it if it does not finish."""
    try:
        custodian.send_signal(signal.SIGTERM)
        custodian.wait(timeout=STOP_GRACE + 3 * SWEEP_LIMIT + 5)
    except subprocess.TimeoutExpired:
        custodian.kill()
        custodian.wait()
        stop_strays(run_id)


_ERRORS = {'ValueError': ValueError, 'SubprocessError': subprocess.SubprocessError}


def _read_outcome(path, custodian_status, run_id, directory, started):
    # The custodian exits zero only after replacing the outcome. A file
    # at that path alone cannot establish a successful publication.
    try:
        record = _read_json(path, _OUTCOME_LIMIT) if custodian_status == 0 else None
    except (OSError, ValueError, RecursionError):
        record = None
    error = record['error'] if type(record) is dict and set(record) == {'error'} else None
    if (type(error) is dict and set(error) == {'type', 'message', 'errno'}
            and type(error['type']) is str and type(error['message']) is str
            and (error['errno'] is None or type(error['errno']) is int)):
        message = error['message']
        if error['errno'] is not None:
            raise OSError(error['errno'], message)
        raise _ERRORS.get(error['type'], RuntimeError)(message)
    outcome = _outcome_from(record)
    if outcome is not None:
        return outcome
    result = stop_strays(run_id)
    if custodian_status == _OUTCOME_NO_SPACE:
        problem = ('The command outcome is unknown. Insufficient storage space or quota prevented '
                   'saving the outcome. Check the run volume before retrying.')
    else:
        problem = f'The custodian ended without an outcome (exit status {custodian_status}).'
    if result['remaining']:
        problem += f' Processes of the run still alive: {result["remaining"]}.'
    return Outcome('unknown', None, round(time.monotonic() - started, 3), result['killed'],
                   _directory_size(directory), problem)


def _outcome_from(record):
    names = {field.name for field in fields(Outcome)}
    if type(record) is not dict or set(record) != names or record['state'] not in STATES:
        return None
    state, status, problem = record['state'], record['exit_status'], record['problem']
    if (type(record['seconds']) not in (int, float) or not 0 <= record['seconds'] < math.inf
            or type(record['strays']) is not int or record['strays'] < 0
            or type(record['bytes']) is not int or record['bytes'] < 0
            or (problem is not None and type(problem) is not str)):
        return None
    never_started = state == 'cancelled' and record['seconds'] == 0 and record['strays'] == 0
    if not (type(status) is int or (status is None and (state == 'unknown' or never_started))):
        return None
    if ((state == 'succeeded' and status != 0) or (state == 'failed' and status == 0)
            or (state not in ('failed', 'unknown') and problem is not None)):
        return None
    return Outcome(**record)


def termination_hint(directory):
    """For diagnosis after builder loss only. The file cannot authenticate the custodian or its exit."""
    try:
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            record = _read_json(OUTCOME_FILE, _OUTCOME_LIMIT, dir_fd=fd)
        finally:
            os.close(fd)
        outcome = _outcome_from(record)
    except (OSError, ValueError, RecursionError):
        return None
    if outcome is None or outcome.state in ('succeeded', 'unknown'):
        return None
    code = outcome.exit_status
    if code is None or not -64 <= code <= 255 or outcome.seconds > 2**53 - 1:
        return None
    reason = f'signal {-code}' if code < 0 else f'exit code {code}'
    return (f'Unverified local launcher record reports {outcome.state} after {outcome.seconds:.3f} s '
            f'({reason}). The run remains unknown.')


# --- the custodian ------------------------------------------------------------

def _custodian_main(arguments):
    """Entry point of `python -m tuldok_project.launcher <description file>`."""
    requests = []
    for signum in _STOP_SIGNALS:
        signal.signal(signum, lambda number, frame: requests.append(number))
    signal.pthread_sigmask(signal.SIG_UNBLOCK, _STOP_SIGNALS)
    if len(arguments) != 1:
        print('usage: python -m tuldok_project.launcher <description file>', file=sys.stderr)
        return 2
    try:
        description = _read_json(arguments[0], _DESCRIPTION_LIMIT)
        directory = description['directory']
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        print(f'custodian: cannot read {arguments[0]}: {error}', file=sys.stderr)
        return 2
    finally:
        _unlink_quietly(arguments[0])  # it may hold secrets from the environment
    try:
        _prctl(PR_SET_PDEATHSIG, signal.SIGTERM)
        if os.getppid() != description['parent']:  # the caller died before prctl took effect
            requests.append(signal.SIGTERM)
        for name, value in description['timing'].items():
            if name in _TIMING and type(value) in (int, float) and value > 0:
                globals()[name] = value
        _prctl(PR_SET_CHILD_SUBREAPER, 1)
        _check_arguments(description['argv'], description['env'], description['run_id'],
                         directory, description['limits'])
        env = dict(description['env'])
        env[RUN_ID_VARIABLE] = description['run_id']
        record = asdict(_supervise(description['argv'], description['cwd'], env, description['run_id'],
                                   directory, description['limits'], requests,
                                   fast_cancel=description.get('fast_cancel') is True,
                                   checkpoint_on_interrupt=description.get('checkpoint_on_interrupt') is True))
    except Exception as error:
        record = {'error': {'type': type(error).__name__, 'message': str(error),
                            'errno': error.errno if isinstance(error, OSError) else None}}
    temporary = os.path.join(directory, f'.{OUTCOME_FILE}.{os.getpid()}')
    try:
        _write_new(temporary, json.dumps(record).encode(), 0o644)
        os.replace(temporary, os.path.join(directory, OUTCOME_FILE))
    except OSError as error:
        _unlink_quietly(temporary)
        if error.errno in (errno.ENOSPC, errno.EDQUOT):
            return _OUTCOME_NO_SPACE
        print(f'custodian: cannot write the outcome: {error}', file=sys.stderr)
        return 3
    return 0


def _unlink_quietly(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def _open_log(directory, name):
    return os.open(os.path.join(directory, f'{name}.log'),
                   os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC, 0o644)


def _supervise(argv, cwd, env, run_id, directory, limits, requests, *, fast_cancel=False,
               checkpoint_on_interrupt=False):
    """Start the command, watch it, stop it if asked, sweep, and return its Outcome."""
    # A request can arrive after the builder's final check, including during
    # custodian startup. Do not spawn a process just to signal it.
    if requests or os.path.lexists(os.path.join(directory, CANCEL_FILE)):
        return Outcome('cancelled', None, 0.0, 0, _directory_size(directory))
    started = time.monotonic()
    stdout = _open_log(directory, 'stdout')
    try:
        stderr = _open_log(directory, 'stderr')
        try:
            child = subprocess.Popen(
                list(argv), cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=stdout,
                stderr=stderr, start_new_session=True, close_fds=True,
                preexec_fn=_child_setup(os.getpid()))
        finally:
            os.close(stderr)
    finally:
        os.close(stdout)
    sweeper = _Sweeper(run_id, child.pid)
    exited = select.poll()
    pidfd = os.pidfd_open(child.pid)
    exited.register(pidfd, select.POLLIN)
    try:
        try:
            with _file_events.listen(directory, pidfd=pidfd) if fast_cancel else nullcontext() as wake:
                reason = _watch(exited, sweeper, started, directory, limits, requests, wake=wake,
                                checkpoint_on_interrupt=checkpoint_on_interrupt)
        except BaseException:
            _stop(exited, sweeper)
            _finish(child, sweeper)
            raise
        leader_gone = True
        if reason is not None:
            leader_gone = _stop(exited, sweeper)
        if leader_gone:
            killed, survivors, status = _finish(child, sweeper)
        else:
            killed, survivors, status = set(), [child.pid], None
    finally:
        os.close(pidfd)
    size = _directory_size(directory)
    problem = None
    if status is None:
        state, problem = 'unknown', 'The command could not be stopped.'
    elif survivors:
        state, problem = 'unknown', f'Processes of the run could not be stopped: {sorted(survivors)}.'
    elif reason is not None:
        state = reason
    elif status != 0:
        state = 'failed'
        if status > 0:
            problem = _resource_hint(directory)
    elif size > limits['disk_bytes']:
        state = 'over-disk'  # finished between two measurements but over the limit
    elif checkpoint_on_interrupt and signal.SIGINT in requests:
        # An ordinary zero exit must not start the next build step after Ctrl+C.
        state = 'cancelled'
    else:
        state = 'succeeded'
    return Outcome(state, status, round(time.monotonic() - started, 3), len(killed), size, problem)


def _leader_exited(exited, timeout=0.0):
    return bool(exited.poll(int(timeout * 1000)))


def _watch(exited, sweeper, started, directory, limits, requests, *, wake=None, checkpoint_on_interrupt=False):
    """Wait for the leader to exit or for a reason to stop it; return that reason or None."""
    cancel_path = os.path.join(directory, CANCEL_FILE)
    deadline = started + limits['wall_seconds']
    next_disk = started + DISK_INTERVAL
    checkpoint_at = None
    interrupted = False
    expiry = 'timed-out'
    if checkpoint_on_interrupt or run_limits.CHECKPOINT_MARGIN in limits:
        from . import checkpoint_stop
    if run_limits.CHECKPOINT_MARGIN in limits:
        checkpoint_at = started + (limits['wall_seconds'] - limits[run_limits.CHECKPOINT_MARGIN])
    next_scan = started + WATCH_INTERVAL
    while not _leader_exited(exited):
        now = time.monotonic()
        # Snapshot once per tick. A handler can append between any two checks.
        signals = requests.copy()
        save_requested = checkpoint_on_interrupt and signals == [signal.SIGINT]
        if (signals and not save_requested) or os.path.lexists(cancel_path):
            return 'cancelled'
        if now >= deadline:
            return expiry
        if now >= next_disk:
            next_disk = now + DISK_INTERVAL
            if _directory_size(directory) > limits['disk_bytes']:
                return 'over-disk'
        if save_requested and not interrupted:
            try:
                checkpoint_stop.request_registered(directory, sweeper.run_id)
            except checkpoint_stop.ProjectError:
                return 'cancelled'
            interrupted = True
            checkpoint_at = None
            if now + INTERRUPT_WAIT < deadline:
                deadline, expiry = now + INTERRUPT_WAIT, 'cancelled'
        interval = min(WATCH_INTERVAL, CANCEL_INTERVAL)
        if checkpoint_at is not None:
            if now < checkpoint_at:
                interval = min(interval, checkpoint_at - now)
            else:
                try:
                    checkpoint_stop.request_registered(directory, sweeper.run_id)
                except checkpoint_stop.ProjectError:
                    # Registration can come late. Retry only until the existing hard stop.
                    pass
                else:
                    checkpoint_at = None
        # Disk checks and a checkpoint request can consume part of this interval.
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            # As at the top of the loop, only stop a leader that is still running.
            return None if _leader_exited(exited) else expiry
        interval = min(interval, remaining)
        if wake is not None:
            wake(interval)
        elif _leader_exited(exited, interval):
            break
        # Do not scan the process table at the faster cancel-file cadence.
        now = time.monotonic()
        if next_scan <= now < deadline:
            sweeper.scan(children_only=True)  # reap adopted orphans as they exit
            next_scan = now + WATCH_INTERVAL
    return None


def _signal_run(sweeper, signum):
    try:
        os.killpg(sweeper.leader, signum)
    except (ProcessLookupError, PermissionError):
        pass
    for pid in sweeper.scan():
        sweeper.signal(pid, signum)


def _stop(exited, sweeper):
    """SIGTERM to the run, STOP_GRACE seconds, then SIGKILL; whether the leader has exited."""
    _signal_run(sweeper, signal.SIGTERM)
    deadline = time.monotonic() + STOP_GRACE
    while time.monotonic() < deadline:
        if _leader_exited(exited) and not sweeper.scan():
            return True
        time.sleep(SWEEP_PAUSE)
    _signal_run(sweeper, signal.SIGKILL)
    return _leader_exited(exited, SWEEP_LIMIT)


def _finish(child, sweeper):
    """Sweep the exited run, reap the leader, then reap every other child until none is left.

    Returns (killed pids, survivors, exit status).
    """
    deadline = time.monotonic() + SWEEP_LIMIT
    killed, survivors = sweeper.sweep(SWEEP_LIMIT)
    try:
        status = child.wait(timeout=max(0.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        return killed, survivors, None
    sweeper.leader = None  # reaped: its ids may now be reused, so they no longer identify the run
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return killed, survivors, status
        if pid:
            continue
        alive = sweeper.scan(children_only=True)
        if time.monotonic() >= deadline:
            return killed, sorted(set(survivors) | set(alive)), status
        for pid in alive:
            if sweeper.signal(pid, signal.SIGKILL):
                killed.add(pid)
        time.sleep(SWEEP_PAUSE)


# --- progress -----------------------------------------------------------------

def _decode_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate key')
            result[key] = value
        return result

    def refuse(constant):
        raise ValueError('non-finite number')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=refuse)


def _event(tail, starts_mid_file):
    """The last complete, valid tuldok_progress_v1 line in tail, or None."""
    lines = tail.splitlines(keepends=True)
    if starts_mid_file and lines:
        lines = lines[1:]  # the first line was cut by the tail and may be any suffix
    for line in reversed(lines):
        if len(line) > EVENT_LINE_LIMIT or not line.endswith(b'\n'):
            continue
        try:
            value = _decode_json(line)
            if type(value) is not dict or set(value) != {'format', 'stage', 'completed', 'total', 'metrics'}:
                continue
            if value['format'] != 'tuldok_progress_v1' or type(value['stage']) is not str \
                    or not _NAME.fullmatch(value['stage']):
                continue
            if not (type(value['completed']) is int and type(value['total']) is int
                    and 0 <= value['completed'] <= value['total'] <= 1000000):
                continue
            metrics = value['metrics']
            if type(metrics) is not dict or len(metrics) > 8 or any(
                    not _NAME.fullmatch(name) or type(number) not in (int, float)
                    or not math.isfinite(number) for name, number in metrics.items()):
                continue
            return value
        except (ValueError, TypeError, OverflowError, RecursionError):
            continue
    return None


def _tail(directory_fd, name):
    """(last LOG_TAIL bytes, total size) of a regular log file, or (b'', None)."""
    try:
        descriptor = os.open(f'{name}.log', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                             dir_fd=directory_fd)
    except OSError:  # missing, a symbolic link, or unreadable
        return b'', None
    try:
        status = os.fstat(descriptor)
        if not stat.S_ISREG(status.st_mode):
            return b'', None
        start = max(0, status.st_size - LOG_TAIL)
        return os.pread(descriptor, LOG_TAIL, start), status.st_size
    finally:
        os.close(descriptor)


def _resource_hint(directory):
    """Recognize reported errors, never infer exhaustion from a signal or copy trainer text."""
    try:
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            raw, size = _tail(fd, 'stderr')
        finally:
            os.close(fd)
    except OSError:
        return None
    if size is None:
        return None
    if size > len(raw):
        raw = raw.partition(b'\n')[2]  # first line might start mid-message
    raw = raw.replace(b'\r\n', b'\n').rstrip(b'\n')
    last = raw.rpartition(b'\n')[2]
    # torch.save may fail a second time when closing the archive. Only
    # look behind this specific chained failure, never a generic short write.
    if last.startswith(b'RuntimeError: [enforce fail at inline_container.cc:') and b'unexpected pos ' in last:
        cause, separator, _ = raw.rpartition(
            b'\n\nDuring handling of the above exception, another exception occurred:\n\nTraceback (most recent call last):')
        if separator:
            last = cause.rpartition(b'\n')[2]
    if last.startswith((b'OSError: [Errno 28] ', b'OSError: [Errno 122] ')):
        return ('The command reported insufficient storage space or quota. Check free space and quotas '
                'on the output and temporary volumes before retrying.')
    if (last == b'MemoryError' or last.startswith((b'MemoryError: ', b'OSError: [Errno 12] '))
            or (last.startswith(b'RuntimeError: ') and b"DefaultCPUAllocator: can't allocate memory" in last)):
        return ('The command reported a host memory allocation failure. Check process limits, '
                'available RAM and data loader memory before retrying.')
    return None


def progress(directory):
    """Log tails and the latest progress event of a run directory.

    Returns {'stdout', 'stderr': text of at most the last LOG_TAIL bytes,
    'stdout_bytes', 'stderr_bytes': total sizes (None when the log is absent
    or not a regular file), 'event': the latest valid progress event or None}.
    Neither the directory nor the logs are followed when they are links.
    """
    result = {'event': None}
    for name in LOGS:
        result[name], result[f'{name}_bytes'] = '', None
    try:
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError:
        return result
    try:
        for name in LOGS:
            raw, size = _tail(directory_fd, name)
            result[name] = _CONTROL.sub('', raw.decode('utf-8', errors='replace'))
            result[f'{name}_bytes'] = size
            if name == 'stdout' and size is not None:
                result['event'] = _event(raw, size > len(raw))
    finally:
        os.close(directory_fd)
    return result


if __name__ == '__main__':
    sys.exit(_custodian_main(sys.argv[1:]))
