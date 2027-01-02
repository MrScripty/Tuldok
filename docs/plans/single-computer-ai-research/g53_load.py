"""G53 controlled CPU load. Run only in the isolated one-core decoder study."""
import os
import subprocess
import sys
import time

MODES = ('ordinary', 'cpu', 'sleep', 'competition')
PEER = """
import select, sys, time
deadline = time.monotonic() + 10
print('ready', flush=True)
while not select.select([sys.stdin], [], [], 0)[0]:
    if time.monotonic() >= deadline:
        sys.exit(2)
    until = time.monotonic() + .002
    while time.monotonic() < until:
        pass
"""


class Load:
    def __init__(self, rotation):
        if len(os.sched_getaffinity(0)) != 1 or os.environ.get('CUDA_VISIBLE_DEVICES'):
            raise RuntimeError('Use one logical CPU with CUDA hidden.')
        self.rotation = rotation
        self.peer = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close_peer()

    def close_peer(self):
        if self.peer:
            self.peer.stdin.close()
            self.peer.stdout.close()
            if self.peer.wait() != 0:
                raise RuntimeError('The bounded peer exited before the block finished.')
            self.peer = None

    def prepare(self, step):
        self.mode = (step // 12 + self.rotation) % 4
        if step % 12 == 0:
            self.close_peer()
            if MODES[self.mode] == 'competition':
                self.peer = subprocess.Popen([sys.executable, '-I', '-S', '-c', PEER],
                                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                if self.peer.stdout.readline() != b'ready\n':
                    raise RuntimeError('Peer failed to start.')

    def apply(self):
        if MODES[self.mode] == 'cpu':
            end = time.thread_time() + .025
            while time.thread_time() < end:
                pass
        elif MODES[self.mode] == 'sleep':
            time.sleep(.025)
