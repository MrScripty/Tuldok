"""Reproduce an exit race with a simulated device row under the real Linux custodian."""
import json
from pathlib import Path
import sys
import tempfile
import time
from uuid import uuid4

from tuldok_project import gpu_guard, launcher

TRAINER = """
import mmap, os, time
from pathlib import Path
regions = [mmap.mmap(-1, 4096) for _ in range(190000)]
Path('pid.tmp').write_text(str(os.getpid()))
os.replace('pid.tmp', 'pid')
while not Path('release').exists():
    time.sleep(0.001)
Path('done').write_text('complete')
os._exit(0)
"""


class Probe:
    def __init__(self, root, run):
        self.root = root
        self.run = run
        self.previous = None
        self.released = None
        self.running = False

    def read(self):
        jobs = []
        if self.running and self.released is None:
            if (self.root / 'pid').exists():
                pid = int((self.root / 'pid').read_text())
                jobs = [(pid, 780 * gpu_guard.MIB)]
                if pid == self.previous:
                    (self.root / 'release').touch()
                    deadline = time.monotonic() + 3
                    while launcher.carries_run(pid, self.run):
                        if time.monotonic() > deadline:
                            raise TimeoutError('Trainer did not release its environment.')
                    self.released = time.monotonic()
                self.previous = pid
        return 20 * 2**30, 16 * 2**30, 4, jobs


def run_once(root):
    run = uuid4().hex
    monitor = gpu_guard.Monitor(dict(reserve_mib=8192, limit_mib=6144), run)
    probe = Probe(root, run)
    monitor.sample(probe, running=False)
    probe.running = True
    outcome = monitor.run(probe, dict(argv=[sys.executable, '-I', '-c', TRAINER],
                                      cwd=str(root), env={'CUDA_VISIBLE_DEVICES': ''}, directory=str(root),
                                      run_id=run, limits=dict(wall_seconds=12, disk_bytes=1024**2)))
    if probe.released is None or (root / 'done').read_text() != 'complete':
        raise RuntimeError('No final reading.')
    return dict(state=outcome.state, status=outcome.exit_status, strays=outcome.strays, stop=monitor.report['stop'],
                outcome_ms=round(1000 * (time.monotonic() - probe.released), 1))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory:
        print(json.dumps(run_once(Path(directory))))
