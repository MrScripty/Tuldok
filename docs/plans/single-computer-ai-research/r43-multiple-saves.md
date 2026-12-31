# R43 · Is the recent checkpoint report still valid after a long read?

## Decision before implementation and timings

At 3abd0cd5 a full review hashes up to eight checkpoints, newest
first, up to 8 GiB. Test whether replacing the newest state or
receipt during an older read or moving the entire checkpoint directory
can leave a verified identity in the returned report. Refuse stale
identities. Preserve the byte limits, output order, lock behavior,
failure statuses and independent rechecks during continuation.

Test a bounded second reader when two large checkpoints qualify.
No additional worker on a single allowed CPU, a single eligible
slot or small states. Require joined readers before releasing the
root lock, bounded memory and a safe fallback when threads are
unavailable. Test one or both damaged states and a partial read.
Watch for an error in one worker hiding another.

Use a new CPU continuation from the B48 decoder at step 24. Publish
25 and 26 with the trainer writer, check both and explicitly restore
26 to reach 27. Require exact agreement with B48 for every update.
Use the retained R21 interrupted plume saves at 600 and 739 as
the small control. Verify archived inputs before use. No training
on the GPU. Limit to logical CPUs 4 and 6, one math thread, hidden
CUDA and 4 GiB with no swap. Stop on a trace or integrity discrepancy.

Measure elapsed and process CPU time for a full in-process report.
Compare 3abd0cd5, the candidate and direct Python with the expected
run and paths already supplied and the same SHA-256 digests. Give
the direct control two parallel readers on the large files too.
Verify every identity, length, order and count against a separate
inventory. One warmup each, then all six orders. One report per
decoder trial and 100 per plume trial. Keep all observations. Repeat
on one CPU. Record peak RSS and method order. Target at least 10%
lower median elapsed time for the two-core decoder against the prior
implementation, at most 15% additional CPU time and peak RSS below
64 MiB for the reader. Report slowdowns over 10% on both controls.
A component win against direct requires 10% less median time as well.
This excludes discovery of the project, human choice, staging, loading
and actual training. Do not count it as a recovery workflow win.
