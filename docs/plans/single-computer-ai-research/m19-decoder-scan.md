# M19 · Can four CPU cores shorten decoder diagnosis?

## Decision before editing the scanner

[M17](m17-weight-reductions.md) still took 7–8% longer than the
mapped control to compare verified local and full attention decoder
exports. On 39eb5750 the NumPy scanner uses one helper even with
more CPUs available. Test using up to three while keeping file I/O
and ordered merges on the caller. Preserve the eight-million value
threshold, small and serial scans, scratch limit of 1.5 MiB per
worker and 262,144-value pieces. Require exact equality with the
existing scanner including nonfinite, tail, mixed precision,
sharding, metadata and error cases. Exercise failed worker startup,
worker exceptions and file replacement. No extra dependencies,
memory mapping of untrusted files or changes to the Python and
stored-bit engines.

Use the [M15](m15-changed-tensors.md) local versus full, changed
save interval and image raw versus EMA pairs. Check input digests
before and after. Compare both scanner versions and both M15 mapped
controls at two and four workers, with one math thread each. Also
repeat the [M16](m16-paired-verification.md) saved operation on the
different decoders, locating the runs by recipe and verifying both
complete trees before and after each scan. Include the reported
origins. Check every tensor and total against the independent M13
calculation at 1e-10 relative or 1e-12 absolute tolerance. Exclude
imports, client preparation and correctness checks from timing.

Run with four logical CPUs (2, 4, 6, 10), CUDA hidden, 4 GiB and
no swap. Warm filesystem, clear process digest caches before each
answer. After a warmup use the six rotations by method number of
0 1 5 2 4 3 twice. Repeat with reversed project and order lists in
a fresh process. Record wall and process CPU time. Keep the change
only with 10% lower median wall time versus the prior changed
decoder scan in both passes, no median regression over 10% in both
passes for another task, and no more than 30% extra median CPU time
in either changed scan. Otherwise retain the trial separately.
A competitive win requires the complete saved operation to beat
the fastest direct control by 10% on both passes. If adopted, repeat
the 20,029,440-value mixed precision checks and billion-value BF16
scans under 128 MiB peak RSS. No training or human timing claims.

## Follow-up protocol after the two timing passes

The changed scan saved 2.83% in forward order and took 28.49% longer
in reverse order. The adoption rule failed. To distinguish changes
in reading, computation and waiting, instrument the trial on this
same pair. Vary only the requested helper count between zero, one
and three on the same four CPUs. Use one warmup then all six orders.
Hold the full report fixed. Require exact agreement for every answer.

Measure elapsed time and per-thread CPU nanoseconds for the caller
during file reads, NumPy reductions, submission and waiting for results.
Report all other caller time as a residual. Measure helper reductions
separately and include their overlap with caller reductions. Count jobs
and the maximum simultaneous reduction calls. Time spent inside a call
can include scheduling and interpreter waits. These intervals cannot
identify a hardware bottleneck or replace uninstrumented timings.

### Second profile rule

During the first profile the shared host had high CPU contention.
The median time spent in reads with three helpers was 1,090 ms
elapsed and 269 ms on the caller's CPU. A read interval includes
descheduling. Keep those observations. Attempt one further profile
if the 10-second CPU pressure average falls to 10% or below within
90 seconds, recording admission samples and end pressure. Keep all
results regardless of later pressure. This cannot change the adoption
decision. It tests whether the measured distribution persists in a
second interval.
