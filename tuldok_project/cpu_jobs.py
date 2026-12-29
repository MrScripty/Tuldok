"""Bounded groups of independent local CPU commands. The build owns every run."""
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
        self.release = threading.Event()

    def prepared(self):
        # Each callback can reopen the project. No sibling may be accessing
        # it until all start callbacks have returned or their worker ended.
        self.ready.set()
        self.release.wait()

    def submit(self, pool, build, commands):
        self.release.clear()
        futures = []
        try:
            for reference, subject in commands:
                if self.interrupted:
                    break
                self.ready = threading.Event()
                future = pool.submit(build.run_one, reference, subject, group=self)
                futures.append(future)
                # Preparation may fail before the worker reaches prepared().
                future.add_done_callback(lambda _, ready=self.ready: ready.set())
                self.ready.wait()
        finally:
            self.release.set()
        return futures

    def interrupt(self, signum, frame):
        self.interrupted = True

    def tick(self, seconds):
        if self.interrupted:
            return launcher.STOP


def require_foreground():
    if threading.current_thread() is not threading.main_thread():
        raise ProjectError('Request parallel CPU commands from the foreground CLI.', 'invalid')


def groups(steps, jobs):
    """Keep the reviewed topological order. Only adjacent independent CPU recipes can share a batch."""
    batch, names = [], set()
    for step in steps:
        eligible = (jobs > 1 and step['kind'] == 'recipe' and step['action'] == 'build'
                    and not step['resources']['gpu'] and step['step'] is None)
        if batch and (not eligible or len(batch) == jobs or any(
                item['reference'] in names for item in step['inputs'].values())):
            yield batch
            batch, names = [], set()
        if eligible:
            batch.append(step)
            names.add(step['reference'])
        else:
            yield [step]
    if batch:
        yield batch


def run(build, commands, jobs):
    group = _Group()
    with ExitStack() as stack:
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous = signal.getsignal(sig)
            if previous is not None:
                signal.signal(sig, group.interrupt)
                stack.callback(signal.signal, sig, previous)
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=jobs))
        # Finish the entire approved group before admitting any more work.
        for start in range(0, len(commands), jobs):
            if group.interrupted:
                return False
            current = commands[start:start + jobs]
            with usage.stage('command'):
                futures = group.submit(pool, build, current)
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
