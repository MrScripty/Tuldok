"""Drive GPU scheduling in Chromium with a CPU stand-in and a disposable database."""

import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

from acceptance_text_project import ROOT, installation
from tuldok_project import gpu_guard, v1


def serve_fixture():
    """Only enable monitoring after redirecting every reading to the test script."""
    root = Path(os.environ['TULDOK_PROJECT_HOME']).parent
    helper = root / 'probe.py'
    shutil.copyfile(ROOT / 'tests/project_gpu_probe_stand_in.py', helper)
    reading = dict(total=24576 << 20, free=12000 << 20, utilization=41, compute=[])
    # A compute allocation is live on the first training tick. Do not repeat
    # a dead PID while the supervisor collects the finished process.
    (root / 'readings.json').write_text(json.dumps([reading, reading, dict(reading, own=512 << 20), reading]))
    gpu_guard.PROBE = helper
    os.environ.update(TULDOK_GPU_RESERVE_MIB='3000', TULDOK_GPU_LIMIT_MIB='6000')
    runpy.run_path('app.py', run_name='__main__')


def memory_fixture():
    """Two synthetic CUDA phases for the browser. The stand-in trainer has no torch."""
    stats = dict(allocated_bytes=470_000_000, reserved_bytes=500_000_000,
                 peak_allocated_bytes=480_000_000, peak_reserved_bytes=520_000_000)
    forward = dict(weights_bytes=128_000_000, buffers_bytes=0, gradients_bytes=0, optimizer_bytes=256_000_000,
                   inputs_bytes=4_000_000, activations_bytes=64_000_000, temporary_bytes=None,
                   tensor_bytes=452_000_000, allocator=stats)
    backward = dict(forward, gradients_bytes=128_000_000, activations_bytes=None,
                    tensor_bytes=516_000_000, allocator=None)
    return dict(format='tuldok_memory_v1', samples=[
        dict(phase='forward', devices={'cuda:0': forward}, skipped_tensors=0),
        dict(phase='backward', devices={'cuda:0': backward}, skipped_tensors=1)])


def exercise():
    with tempfile.TemporaryDirectory(prefix='cuda-author-') as tmp, installation(Path(tmp)) as env:
        root = Path(tmp)
        repo = root / 'repository'
        repo.mkdir()
        interpreter = root / 'fixture-interpreter'
        shutil.copyfile(ROOT / 'tests/project_cuda_stand_in.py', interpreter)
        interpreter.chmod(0o700)
        (root / 'private').mkdir()
        env.update(TULDOK_PROJECT_HOME=str(root / 'private'), CUDA_VISIBLE_DEVICES='fixture-only')
        for key in (gpu_guard.RESERVE, gpu_guard.LIMIT):
            env.pop(key, None)
        for key in ('DISPLAY', 'WAYLAND_DISPLAY', 'XAUTHORITY'):
            env.pop(key, None)

        def git(*args):
            subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
                            '-c', 'commit.gpgsign=false', *args], cwd=repo, check=True)

        def browser(phase):
            subprocess.run(['node', 'tests/acceptance_project_workspace.cjs', repo / 'project', interpreter,
                            '--text-study', root / phase], cwd=ROOT, env=dict(env, TULDOK_TEST_PHASE=phase),
                           check=True, timeout=180)

        v1.initialize(repo / 'project', 'CUDA authoring')
        (repo / 'fit.py').write_text(f"""import os, pathlib, sys, time
assert os.environ['CUDA_VISIBLE_DEVICES'] == ''
pathlib.Path({str(root / 'pid')!r}).write_text(str(os.getpid()))
sys.path.insert(0, {str(ROOT)!r})
from tuldok_log import TrainingCost, WorkMeter
meter = WorkMeter('toy', 'images', batch_size=8, precision='fp32', synchronize=lambda: None,
                  training=TrainingCost('fixture-v1', 'tiny', 9007199254740993, warmup_steps=2),
                  schedule={{'validation': 1}})
with meter.step() as step:
    time.sleep(0.1)
    step.compute(8)
    time.sleep(1.2)
with meter.phase('validation') as phase:
    time.sleep(0.01)
    phase.retain(0)
meter.publish()
pathlib.Path(os.environ['TULDOK_MEMORY_REPORT']).write_text({json.dumps(memory_fixture())!r})
(pathlib.Path(sys.argv[1]) / 'metrics.json').write_text('{{"loss":0.125}}')
""")
        git('init', '-q')
        git('add', 'project', 'fit.py')
        git('commit', '-qm', 'Fixture source')
        browser('cuda-author')
        browser('cuda-scratch')
        git('add', 'project')
        git('commit', '-qm', 'Save reviewed step')
        browser('cuda-replay')
        checks = (root / 'checks').read_text().splitlines()
        if checks != ['reserved'] * 3:
            raise AssertionError(f'Expected connection and two launch checks under the slot, saw {checks}')


if __name__ == '__main__':
    exercise()
