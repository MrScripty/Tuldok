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
