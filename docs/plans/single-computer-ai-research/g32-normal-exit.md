# G32 · Can a clean trainer exit lose the final product?

On December 30 the second G31 decoder trial wrote both files and
exited with status zero and no strays. The GPU monitor stopped on
ownership at sample 43. No product was accepted. No process status
sample was retained, so its exact cause remains unknown.

## Reproduction and acceptance before implementation

On Linux 7.0.0-31, with CUDA hidden, start a child with the launcher's
run ID and separate 4 KiB mappings. Simulate a 780 MiB device reading.
Let the child exit normally with status zero. As soon as the run ID
disappears, present the same final reading. At 2b79709f a 60,000-region
process passed at 178.5 ms. Three 110,000-region processes were refused
near 200 ms and exited after 321.0, 374.9 and 371.3 ms. All four had
one thread and PF_EXITING in the process flags while still reporting R.

Only when every pending job matches its recorded start and Linux
marks the sole remaining thread as exiting, allow the same shared
500 ms limit as during cancellation. Keep 200 ms otherwise. Require
the existing exit confirmation separately. Verify stale PIDs, live
workers, ambiguous state, missing reads, outside work, pressure,
mixed groups and timeout. Simulate 350 ms and 600 ms. Repeat the
normal exits on CPU. Do not retry GPU work as part of this change.

## Recheck under the custodian

The same 110,000-region test repeated in 145–163 ms, below both
timeouts. Increase to 190,000 regions. Alternate original and updated
in order AB BA AB. With the original reader two of three failed
and one process was already a zombie when checked. With the hint,
all three passed after 282–308 ms.

Now run [the managed reproduction](g32_exit.py) through the real
custodian. It uses a gate to capture one live and one final process
reading. All six children exited zero with no strays. The original
monitor rejected all three. A 500 ms wait alone still rejected two
of three under load. Elapsed times from the missing run ID through
the launcher response were 791, 437 and 382 ms for the original,
896, 1,252 and 433 ms with the longer wait. These include cleanup.

For supervised builds keep a descriptor open for a single confirmed
teardown in progress when the blocking budget expires. Require the
same PID, start, sole thread and PF_EXITING before deferral. Preserve
regular driver checks, the single stale reading rule, memory limits
and explicit cancellation. Check the pinned descriptor without waiting
at subsequent ticks and before accepting any result. Stop if still
unresolved at two seconds from the first check or when the custodian
finishes, whichever comes first. Close on every path. Test late signals,
repeated rows, pressure, deadline, missing confirmation, and errors.
Repeat AB BA AB under the custodian. Continue to record failures.

## Final checks on December 30

The supervisor takes ownership of a single open process descriptor
only after the wait expires and the last-thread hint still matches.
The [Linux stat fields](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html)
are 9 for flags, 20 for thread count and 22 for start ticks. The
installed 7.0.0-31 kernel headers define PF_EXITING as 0x00000004 in
linux/sched.h. A hint cannot authorize publication. A subsequent
driver row for a previously dropped job still fails as external.
Unresolved descriptors trigger ownership at completion or at the
first check at least two seconds from the original check. Polling
can detect a signal later than the actual exit.

Use the managed reproduction from this branch with two clean source
trees on Linux. Use 2b79709f for ORIGINAL, the updated source for
UPDATED and CPU CPython 3.12.3. The child creates 190,000 separate
mappings. Check vm.max_map_count first. The test machine allowed
1,048,576. Keep the system settings unchanged.

```bash
export CUDA_VISIBLE_DEVICES=''
for root in "$ORIGINAL" "$UPDATED" "$UPDATED" "$ORIGINAL" "$ORIGINAL" "$UPDATED"; do
  PYTHONPATH="$root" systemd-run --user --scope --quiet -p MemoryMax=5G -p MemorySwapMax=0 \
    taskset -c 20,22 python docs/plans/single-computer-ai-research/g32_exit.py
done
```

| CPU check | Original ms | Revised ms | Original accepted | Revised accepted |
| --- | --- | --- | ---: | ---: |
| First managed check with descriptor retention | 359.9, 1181.4, 1453.6 | 336.7, 911.7, 2102.3 | 0/3 | 3/3 |
| Final revision | 363.2, 379.8, 335.5 | 381.0, 373.7, 342.4 | 0/3 | 3/3 |

All children exited zero with no strays. Times include returning
the outcome to the caller. They cannot establish when a descriptor
became readable. Tests separately control the signal and clock to
check both boundaries. Replaying the failed hardware attempt remains
open. None of these CPU runs measures NVIDIA driver teardown.

### Regression checks

Use an isolated PostgreSQL 16 database and CPU-only PyTorch. In the
test shell start with the fixture defaults. An initial prototype run
inherited the workstation's monitor policy. The fake CUDA tests then
tried to import nvidia-ml-py in the CPU interpreter and reported 18
errors or failures. A clean test environment passed the prototype suite.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
unset TULDOK_GPU_LIMIT_MIB TULDOK_GPU_BACKGROUND_MIB TULDOK_GPU_RESERVE_MIB
python -m unittest -v test_tuldok_project_{gpu_guard,cuda_trial,launcher}
python -m unittest -v test_tuldok_project_{serving,sweeps}
python -m unittest -v test_tuldok_project_continuation
```

The final tree passed 123 monitor, CUDA trial and launcher tests,
82 serving and sweep tests and 46 ordinary continuation tests.
The two private volume tests skipped in that run passed separately
under the R8 mount namespace with an 8 MiB tmpfs. All 253 passed.
Ruff and the whitespace check passed. Keep the workstation policy
in force for hardware runs. The private decoder-probes-2026-12-30
archive retains the run reports and both rounds of launch tests.
