# R40 · Confirm worker exit when a process disappears during observation

On the decoder recovery branch, [CI job 163528348662](https://github.com/MrScripty/Tuldok/actions/runs/52827455971/job/163528348662)
received unknown instead of ceased at the second status check in
test_actual_supervisor_death_drains_audio_child_and_requires_restart.
The same audio test passed once locally on 0b225aa2. The test and runs.py
match the decoder branch. CI did not record the underlying exception.

On Linux the local process reader returned ceased, unknown, ceased in
three of three trials when the parent waited for the exited child after
opening its stat file but before reading it. Reading that open file
raised ProcessLookupError (ESRCH). Waiting before opening it produced
FileNotFoundError. Waiting after reading it yielded a full zombie record.
A catalog reopening at the middle observation would block new training
as unconfirmed even though the child was gone.

Require one fresh observation on ESRCH. Never approve a restart based
on an unconfirmed read, inaccessible boot ID or a zombie leader with
other threads. Exercise the kernel race with an isolated child, include
failures of the second read, and repeat the real CPU audio supervisor
exit, catalog recovery and explicit training retry. Keep the existing
audio assertions. No new timeouts or signal behavior.

## Results on 30 December 2026

The new catalog test writes a running receipt for an isolated Linux
child and lets the child exit. It waits for exit without collecting
the child. During catalog reopen it collects the child between opening
and reading its real stat file. With 0b225aa2 the run became unknown.
With 1161b605 it became interrupted, without restarting or blocking
the queue. Each of three lower-level repeats observed ceased before,
during and after collection. A missing boot ID now leaves the worker
unconfirmed. A second ESRCH, access denial or truncated record after
a failed lookup also leaves it unconfirmed.

A separate Linux probe started a second thread, exited the leader
with pthread_exit and observed state Z and two threads in the group.
The earlier reader returned ceased. The remaining thread then read
a byte from a pipe and acknowledged it. The new reader returned unknown
until the process exited. The regression test covers the corresponding
stat fields. Audio and other local CPU workers use this reader.
The separate project launcher and GPU monitor were unchanged.

The base checkout also failed EntryGuide on Python 3.12 with 10,283
UTF-8 bytes of CLI help against a 10,240 byte limit. Commit e63e5f3a
shortens the backup and recovery descriptions to bring the total to
10,209 bytes at 80 columns. No options or limits changed.

### Verification

Use a disposable PostgreSQL 16 cluster and temporary folders on Linux.
Point TULDOK_DATABASE_URL only at that cluster. Use CPython 3.12 with
requirements.txt and requirements-training.txt, CPU PyTorch 2.8.0 and
scikit-learn 1.7.2. Set TULDOK_TRAINING_PYTHON to this absolute Python
executable. The local run used two CPUs, 4 GiB and no swap.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m unittest -v test_worker_observation \
  test_runs.RunTests.test_recovery_when_worker_is_reaped_between_open_and_read \
  test_tuldok_project_cli.EntryGuide
python -m unittest -v test_audio_training test_runs test_run_concurrency test_run_coordinator_recovery
```

The four new checks failed against the earlier reader and passed with
the change. Eleven checks passed on a temporary combined tree including
the decoder study and B71. They covered the new tests, the real audio
exit, recovery and explicit retry, the CLI guide and offline diagnosis.
The local audio-reap-2026-12-30 archive holds the logs and the native
thread probe. Even a successful rerun cannot establish which error
the original CI host observed.

The broader CPU run passed 54 tests in 217 seconds. It included
the original four process checks before the isolated child test
was extended to exercise a real catalog. The final four checks
were then verified separately on both revisions. The original
audio test and its assertions are unchanged.
