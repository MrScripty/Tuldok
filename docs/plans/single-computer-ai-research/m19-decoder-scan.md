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

## Results on 1 January 2027

**Keep the original scanner.** On the two 50,563,072-parameter
decoders the trial took 2.83% less time in the first series and
28.49% more in reverse. Median process CPU time rose by 3.64% and
9.87%. With selection, attribution and verification the trial took
2.62% and 12.57% longer than the fastest direct method. Neither
adoption nor the competitive target passed. The [trial patch](m19-prototype.patch)
is retained for replication. No product change is proposed.

Median wall milliseconds follow. Each pair is forward / reverse.
Mapped einsum and blocked dot products use the better of their
two- and four-worker medians per series. The [individual records](m19-times.jsonl)
retain all four controls. The two timing columns in each raw array
give elapsed and process CPU nanoseconds respectively.

| Operation | Released | Trial | Mapped einsum | Mapped blocks |
| --- | ---: | ---: | ---: | ---: |
| Different decoder attention | 302.26 / 190.12 | 293.70 / 244.29 | 328.46 / 236.72 | 230.23 / 165.60 |
| Equal decoder weights | 100.71 / 100.77 | 101.06 / 97.87 | 60.83 / 62.92 | 60.94 / 58.94 |
| Raw and EMA image weights | 9.46 / 9.26 | 9.32 / 9.52 | 10.49 / 10.74 | 8.51 / 7.96 |
| Different decoders with export checks | 505.47 / 568.26 | 508.72 / 614.30 | 495.73 / 545.71 | 513.85 / 555.98 |

All 624 answers including warmups matched the reference. Tuldok
reports agreed exactly. The image task used no helpers in either
version. The two orders are repeats on a shared machine. Differences
between them can include changing contention and clock rates. The
mapped controls use trusted stationary finite FP32 files. The
Tuldok reader retains bounded streaming and checks for replacement.

### Where does the time go?

[Profile records](m19-intervals.json) give elapsed and thread CPU
nanoseconds in that order. The total covers the caller, and helper
rows sum individual worker intervals that may overlap. Overlap
counts elapsed time with at least one helper and the caller both
inside reductions. Median milliseconds follow, excluding warmups.
Columns are separate medians and need not add up.

| Profile | Helpers | Total | Reads | Read CPU | Caller reductions | Overlap | Waiting on results |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First | 0 | 912.94 | 315.16 | 273.63 | 524.85 | 0 | 0 |
| First | 1 | 1,850.63 | 836.80 | 284.08 | 631.99 | 44.21 | 6.95 |
| First | 3 | 1,842.67 | 1,089.71 | 269.42 | 262.96 | 69.03 | 17.21 |
| Repeat | 0 | 426.88 | 169.98 | 167.24 | 227.24 | 0 | 0 |
| Repeat | 1 | 424.38 | 251.69 | 158.59 | 136.57 | 5.69 | 3.58 |
| Repeat | 3 | 440.09 | 290.21 | 168.73 | 94.07 | 21.52 | 13.57 |

The repeat started with 5.01% CPU pressure and ended at 3.68%.
Giving work to three helpers dispatched 128 jobs instead of 80.
No measured pass had four simultaneous reduction calls. In the
repeat the caller spent less time calculating, but elapsed time in
reads rose along with submission and wait time. Explicit waits alone
accounted for under 14 ms by median. Reading two new arrays for
each piece and scheduling work can overlap. These measurements
cannot separate storage time, allocation, interpreter waits and
descheduling. Test overlapping **the next read** with the current
calculation before adding more arithmetic workers. Keep one helper
and measure CPU time in addition to elapsed time.

### Correctness and replay

All 183 selected tests passed against the prototype using private
PostgreSQL 16. The M17 type check matched all 1,274 cases. The
synthetic four versus five shard checks covered all 77 tensors and
20,029,440 values per side for BF16, FP16 and FP32, with exact
expected distances and peak process RSS under 42 MiB. The failed
adoption rule leaves the billion-value check on the existing M17
reader. The two archives' 21 input digests passed before and after.
Applying the patch reproduced the tested source hashes. The private
archive `decoder-scans-2027-01-01` retains the logs.

Use a disposable checkout of 39eb5750, the M17 archive parent as
ARCHIVE and this note's absolute directory as EVIDENCE. Use Python
3.12.3, CPU PyTorch 2.14.0, NumPy 2.3.5 and SafeTensors 0.8.0.
Create a private temporary directory for TMPDIR. From the checkout run

```sh
export PYTHONPATH="$PWD:$PWD/tests:$EVIDENCE" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
measure() {
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 2,4,6,10 python "$@"
}
prior="$TMPDIR/prior.py"
cp tuldok_project/inside_weights.py "$prior"
measure "$EVIDENCE/m19_replay.py" "$ARCHIVE" "$prior" baseline
git apply "$EVIDENCE/m19-prototype.patch"
for order in forward reverse
do
  measure "$EVIDENCE/m19_replay.py" "$ARCHIVE" "$prior" "$order"
done
measure "$EVIDENCE/m19_profile.py" "$ARCHIVE"
measure "$EVIDENCE/m17_types.py" "$prior"
for dtype in BF16 F16 F32
do
  measure scripts/check_weight_comparison.py --scan numpy --runs 1 \
    --parameters 20029440 --shards 4 --dtype "$dtype"
done
```
