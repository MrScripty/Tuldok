"""Where the time of each command and app request goes, recorded only when the owner asks for it.

Set TULDOK_USAGE_LOG to an absolute path, for the command line and the app
alike, and each finished call appends one line to that file: when it started,
its name, who made it, how long it took, how it ended and how much of that time
went to each of STAGES. Nothing else is recorded: no arguments, no paths, no
names of definitions and no text. A call is never refused, changed or failed
because it could not be recorded. Without the variable no file is made and a
stage costs one function call. usage_report.py draws the page from the file.
"""
import contextlib
import fcntl
import functools
import json
import os
import stat
import sys
import threading
import time

LOG_VARIABLE = 'TULDOK_USAGE_LOG'
# In the order the page shows them. Time that no stage claims is Tuldok's own work, 'tuldok'.
STAGES = ('startup', 'database', 'files', 'git', 'waiting', 'command')
CALLERS = ('person', 'agent', 'script', 'unknown')
MAX_BYTES = 16 * 1024 * 1024    # then the file becomes <name>.1, in place of the one before it
_AGENT_VARIABLES = ('CLAUDECODE', 'AI_AGENT', 'CODEX_THREAD_ID', 'CODEX_SANDBOX')
_SESSION_VARIABLES = ('CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID')

_thread = threading.local()     # .call: the _Call this thread is making
_NOTHING = contextlib.nullcontext()


class _Call:
    def __init__(self, surface, name, before):
        self.surface, self.name, self.before = surface, name, before
        self.caller, self.session, self.outcome = 'unknown', '', 'done'
        self.at = time.time() - before
        self.started = self.mark = time.perf_counter()
        self.stages = dict.fromkeys(STAGES, 0.0)
        self.stages['startup'] = before
        self.open = []      # the stages this thread is in; time belongs to the innermost

    def switch(self):
        """Give the time since the last switch to the stage it was spent in."""
        now = time.perf_counter()
        if self.open:
            self.stages[self.open[-1]] += now - self.mark
        self.mark = now

    def line(self):
        total = time.perf_counter() - self.started + self.before
        record = {'v': 1, 'at': round(self.at, 3), 'surface': self.surface, 'name': self.name, 'caller': self.caller,
                  'session': self.session, 'outcome': self.outcome, 'ms': round(total * 1000, 1),
                  'stages': {name: round(seconds * 1000, 1) for name, seconds in self.stages.items() if seconds >= 5e-5}}
        return json.dumps(record, separators=(',', ':')).encode() + b'\n'


class _Stage:
    def __init__(self, call, name):
        self.call, self.name = call, name

    def __enter__(self):
        self.call.switch()
        self.call.open.append(self.name)

    def __exit__(self, *exc):
        self.call.switch()
        self.call.open.pop()


def stage(name):
    """Give the time spent in this block to one of STAGES, less that of any stage inside it."""
    call = getattr(_thread, 'call', None)
    return _NOTHING if call is None else _Stage(call, name)


def note(*, name=None, caller=None, session=None, outcome=None):
    """Say what the current call turned out to be. session tells one caller's calls from another's; only its digest is kept."""
    call = getattr(_thread, 'call', None)
    if call is None:
        return
    if name is not None:
        call.name = name
    if caller is not None:
        call.caller = caller
    if session:
        import hashlib      # here: every build step loads this module
        call.session = hashlib.sha256(os.fsencode(str(session))).hexdigest()[:12]
    if outcome is not None:
        call.outcome = outcome


def note_caller(identity):
    """Use the identity already returned by access.bind, even for refused operations."""
    if getattr(_thread, 'call', None) is not None:
        note(caller='person' if identity['kind'] == 'owner' else 'agent', session=identity.get('credential_id'))


def enabled():
    return os.path.isabs(os.environ.get(LOG_VARIABLE, ''))


@contextlib.contextmanager
def call(surface, name, *, before=0.0):
    """Record this block as one call; before is what the process had already spent on it."""
    if not enabled() or getattr(_thread, 'call', None) is not None:
        yield
        return
    _time_database()
    current = _thread.call = _Call(surface, name, before)
    try:
        yield
    except SystemExit as exc:
        current.outcome = 'done' if exc.code in (None, 0) else 'refused'
        raise
    except BaseException:
        current.outcome = 'failed'
        raise
    finally:
        _thread.call = None
        with contextlib.suppress(Exception):    # a log that cannot be written must not cost anyone their answer
            _append(os.environ[LOG_VARIABLE], current.line())


def command(main):
    """Run a command's main() as one call and return its exit status."""
    if not enabled():
        return main()
    with call('command', 'unknown', before=_process_age()):
        agent = any(os.environ.get(name) for name in _AGENT_VARIABLES)
        person = any(stream is not None and stream.isatty() for stream in (sys.stdin, sys.stdout))
        note(caller='agent' if agent else 'person' if person else 'script',
             session=next((os.environ[name] for name in _SESSION_VARIABLES if os.environ.get(name)), None))
        status = main()
        note(outcome='refused' if status else 'done')
        return status


class TimedLock:
    """A lock whose wait counts as 'waiting'."""

    def __init__(self, lock):
        self._lock = lock

    def __enter__(self):
        with stage('waiting'):
            return self._lock.__enter__()

    def __exit__(self, *exc):
        return self._lock.__exit__(*exc)

    def __getattr__(self, name):
        return getattr(self._lock, name)


def _process_age():
    """Seconds since this process started, to the 10 ms that Linux records; 0 when it cannot be told."""
    try:
        with open('/proc/self/stat', encoding='ascii', errors='replace') as stat:
            ticks = int(stat.read().rpartition(')')[2].split()[19])
        return max(0.0, time.clock_gettime(time.CLOCK_BOOTTIME) - ticks / os.sysconf('SC_CLK_TCK'))
    except (OSError, ValueError, IndexError):
        return 0.0


def _time_database():
    """Count what psycopg waits for its server, wherever a connection is made. Done once, in recording processes only."""
    psycopg = sys.modules.get('psycopg')
    kind = getattr(psycopg, 'Connection', None)
    if kind is None or getattr(kind.wait, '_usage', False):
        return
    wait, connect = kind.wait, kind.connect.__func__

    @functools.wraps(wait)
    def timed_wait(self, *arguments, **options):
        with stage('database'):
            return wait(self, *arguments, **options)

    @functools.wraps(connect)
    def timed_connect(cls, *arguments, **options):
        with stage('database'):
            return connect(cls, *arguments, **options)

    timed_wait._usage = True
    kind.wait, kind.connect = timed_wait, classmethod(timed_connect)
    psycopg.connect = kind.connect


def database_loaded():
    """To be called once a command has imported psycopg, which it does only when it needs a database."""
    if getattr(_thread, 'call', None) is not None:
        _time_database()


@contextlib.contextmanager
def _private_log(path):
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    descriptor = os.open(path, flags, 0o600)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise PermissionError('Usage logging requires a private regular file.')
        yield descriptor, info
    finally:
        os.close(descriptor)


def _append(path, line):
    with _private_log(path) as (descriptor, info):
        if info.st_size + len(line) > MAX_BYTES:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass  # Another process is rotating this file.
            else:
                if os.path.samestat(info, os.stat(path)):
                    os.replace(path, path + '.1')
                    with _private_log(path) as (replacement, _):
                        os.write(replacement, line)
                    return
        os.write(descriptor, line)
