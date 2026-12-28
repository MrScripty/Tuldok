"""Bounded groups of independent local benchmark commands. The build owns every run."""
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import ExitStack
import signal
import threading

from . import launcher, usage
from .errors import ProjectError


class _Group:
    """Serialize project access and forward foreground interrupts to every active custodian."""

    def __init__(self):
        self.lock = threading.Lock()
        self.interrupted = False

    def interrupt(self, signum, frame):
        self.interrupted = True

    def tick(self, seconds):
        if self.interrupted:
            return launcher.STOP


def require_foreground():
    if threading.current_thread() is not threading.main_thread():
        raise ProjectError('Request parallel evaluations from the foreground CLI.', 'invalid')


def run(build, reference, subjects, jobs):
    group = _Group()
    with ExitStack() as stack:
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous = signal.getsignal(sig)
            if previous is not None:
                signal.signal(sig, group.interrupt)
                stack.callback(signal.signal, sig, previous)
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=jobs))
        # Finish the entire approved group before admitting any more work.
        for start in range(0, len(subjects), jobs):
            if group.interrupted:
                return False
            current = subjects[start:start + jobs]
            with usage.stage('command'):
                futures = [pool.submit(build.run_one, reference, subject, group=group) for subject in current]
                # Wait even if one start or publication raised. Siblings own real run records.
                wait(futures)
            items = [f.result() for f in futures if f.exception() is None]
            for item in items:
                build.done.append(item)
                build.on_event('end', item)
            for future in futures:
                if future.exception() is not None:
                    future.result()  # Re-raise after reporting completed siblings.
            if group.interrupted or any(item['state'] != 'succeeded' for item in items):
                return False
    return not group.interrupted
