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
