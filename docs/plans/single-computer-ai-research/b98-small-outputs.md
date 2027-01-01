# B98 · Shorten verification after copying mixed-size outputs

## Protocol before changing the copy path

At 56d59783 an export with at least two CPUs overlaps copy and
verification of large files. Smaller files wait for the final walk
before any hashing. In the B42 plume study each evaluation has
48 small forecast or reference fields. Can checking these files
on the caller while large transfers are running shorten the wait
for a complete verified study?

Keep the one-CPU fallback and public interfaces. Read the destination
after the copy. Keep the final identity and tree check before publishing.
A late edit must fail even when size and modification time are unchanged.
Check worker cleanup, damaged inputs, missing replacements and publication
refusal. No unverified file, new background worker or source mutation.

Repeat [B87](b87-offline-handoff.md) on the three B42 pilot exports,
with the prior and proposed readers, serial Python, concurrent runs
and largest-file-first Python. Include selection, copy, verification
and publication. Use a warmup, then twenty balanced orders per study.
Reverse the methods and studies for the second pass. Also repeat
[B90](b90-transfer-recovery.md) with a changed and a missing fit on
temporary copies. Include the same inventory pin, two-run patch, prior
and proposed Tuldok, and the serial, parallel digest and concurrent
run Python controls. Use the same order design as B87. Clear process
digests before every timed copy. Verify inventories, trees and input
chains outside timing as well. Keep raw observations including warmups.

Use Python 3.12, a warm local ext4 filesystem, CPUs 4, 6, 8 and 10,
one numerical thread, 4 GiB without swap and CUDA hidden. Include
shared-host variation. Exclude interpreter start, fixture setup,
removal and the cost of writing clients. Measure current behavior
first. Require exact agreement, at least 10% less median elapsed time
on plume for one task in both orders and no regression over 10% on
either task on any study in either order to ship. Separately report
whether the candidate saves at least 10% over the fastest direct
control in both orders per task and project. Retain negative findings.
These are exported pilot studies and scripted local tasks. They cannot
establish full-scale recovery, GPU or human performance.

## Follow-up decision

Against the original B90 controls the proposed copy saved 19.56%
and 15.18% for plume recovery and 20.25% and 13.71% for images.
The decoder missed. For benchmark selection the file-level B87 control
was much closer to the candidate than the run-level control.

Before making any competitive claim, repeat recovery with stronger
Python competitors. Retain both Tuldok versions and the four-worker
per-run control. Add largest-file-first scheduling over the resolved
runs on three workers. Also give direct Python the proposed strategy
of copying and checking small files on the caller with three workers
for large files. Start shared data first for that comparison. Both
controls may assume trusted stable files and use the same Tuldok
file and tree hashes. Keep the previous inputs, damage, tasks, warmup,
twenty balanced rounds, two orders, hardware, limits and correctness
checks. Keep all times. Require 10% faster median recovery than the
fastest direct control on each pass of both experiments to describe
a competitive advantage on a pilot. The original adoption rule
still applies to the code change.

## Decision on 1 January 2027

**Keep the earlier verification.** Plume handoff took 24.65% and
21.31% less time. Plume repair took 26.34% and 23.73% less, with
21.16% and 22.98% less in the follow-up. The worst regression in
any cell was 4.38% for forward decoder handoff. No project cleared
the competitive time target against all controls. In particular,
the mixed direct client reduced the plume advantage to 0.70% in
the reverse repair comparison. On images it fell to 3.57%.

The caller now reads back small files while large transfers are
pending. The final walk checks file identities and the complete
tree. A test that held a large copy until a second run's small
file was checked failed on the prior code. On the new code, a
same-size edit with the original modification time restored after
that first check stopped publication in all 50 repetitions. This
demonstrates overlap and detection under the tested filesystem.
It does not isolate how much of the timing change came from overlap
versus avoiding a separate scan for unread files.

Every one of 1,890 timed exports including warmups reproduced the
inventory and four input chains. All 36 negative recovery checks
refused publication. With the dataset added to the patch, all 12
recoveries passed. The original B42 archive passed its checksum
list before and after. The host was shared with other work, including
builds and isolated tests. For example, the previous image selection
took 50.68 ms forward and 176.52 ms in reverse. Compare methods
within an order. A partial percent lead on this host is inconclusive.

## Measurements

Median elapsed milliseconds after warmup. The final columns give
percent saved relative to the previous Tuldok and to the fastest
Python median in that row. Negative values mean slower.
[Observations](b98-times.jsonl) give nanoseconds per method with the
warmup first. The schedule lists the warmup and the ten orders
then repeated for rounds 11 through 20.

* Handoff uses serial copy, four run workers and three file workers
  in columns A, B and C.
* Recovery uses serial copy, parallel hashing and four run workers.
* Strong repeats recovery with four run workers, three file workers
  ordered by size and three workers with small files on the caller.

| Task | Order | Study | Prior | Revised | A | B | C | vs prior % | vs direct % |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| handoff | forward | byte-decoder | 33.98 | 35.47 | 56.25 | 44.71 | 37.94 | -4.38 | +6.52 |
| handoff | forward | character-flow | 50.68 | 44.99 | 79.52 | 52.22 | 44.51 | +11.23 | -1.07 |
| handoff | forward | plume-world | 99.49 | 74.97 | 112.78 | 99.84 | 76.05 | +24.65 | +1.42 |
| handoff | reverse | plume-world | 95.38 | 75.06 | 116.07 | 89.00 | 77.43 | +21.31 | +3.07 |
| handoff | reverse | character-flow | 176.52 | 173.77 | 208.30 | 242.10 | 175.26 | +1.56 | +0.85 |
| handoff | reverse | byte-decoder | 24.42 | 23.49 | 45.59 | 32.09 | 23.61 | +3.82 | +0.52 |
| recovery | forward | byte-decoder | 24.10 | 24.33 | 48.24 | 34.83 | 24.32 | -0.97 | -0.03 |
| recovery | forward | character-flow | 42.00 | 38.12 | 68.22 | 56.45 | 47.80 | +9.24 | +20.25 |
| recovery | forward | plume-world | 70.82 | 52.16 | 92.14 | 77.54 | 64.85 | +26.34 | +19.56 |
| recovery | reverse | plume-world | 83.46 | 63.66 | 111.89 | 92.43 | 75.05 | +23.73 | +15.18 |
| recovery | reverse | character-flow | 40.87 | 40.75 | 63.81 | 59.84 | 47.23 | +0.27 | +13.71 |
| recovery | reverse | byte-decoder | 54.37 | 55.84 | 85.84 | 69.01 | 52.33 | -2.70 | -6.70 |
| strong | forward | byte-decoder | 45.60 | 46.77 | 46.68 | 49.87 | 58.71 | -2.56 | -0.19 |
| strong | forward | character-flow | 67.07 | 59.44 | 68.05 | 71.79 | 70.12 | +11.37 | +12.64 |
| strong | forward | plume-world | 98.17 | 77.40 | 92.70 | 87.62 | 87.89 | +21.16 | +11.67 |
| strong | reverse | plume-world | 73.53 | 56.63 | 68.98 | 65.85 | 57.03 | +22.98 | +0.70 |
| strong | reverse | character-flow | 44.78 | 38.09 | 48.20 | 43.55 | 39.50 | +14.93 | +3.57 |
| strong | reverse | byte-decoder | 19.31 | 18.50 | 17.83 | 20.16 | 19.24 | +4.21 | -3.75 |

## Reproduction

Use the [B42 archive](b42-saved-inputs.md) with the three lineage
directories and a new private scratch directory on the same ext4
volume. Code at 7333ebf7 implements the change. Use the drivers at
7d1f56d3, including the stronger controls. The initial preflight
on CPUs 2, 4, 6 and 10 supplied a separate baseline. All table
comparisons reran both versions together on CPUs 4, 6, 8 and 10.

```bash
set -eu
mkdir -p "$WORK/before/tuldok_project" "$WORK/tmp"
git show 56d59783:tuldok_project/saved_products.py > "$WORK/before/tuldok_project/saved_products.py"
export PYTHONPATH="$PWD:$PWD/tests" TMPDIR="$WORK/tmp" CUDA_VISIBLE_DEVICES=''
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
measure_copy() {
  systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 4,6,8,10 python "$@"
}
for order in forward reverse
do
  measure_copy "$plan/b98_handoff.py" "$ARCHIVE" "$WORK/before" "$WORK/handoff-$order.jsonl" "$order"
  measure_copy "$plan/b98_replay.py" "$ARCHIVE" "$WORK/before" "$order" > "$WORK/recovery-$order.jsonl"
done
for order in forward reverse
do
  measure_copy "$plan/b98_replay.py" "$ARCHIVE" "$WORK/before" "$order" --files > "$WORK/strong-$order.jsonl"
done
```

All 172 tests in 13 modules passed on a private PostgreSQL 16
database with CUDA hidden. A separate integration of the proposed
[R60 final verification](https://github.com/MrScripty/Tuldok/pull/746)
and this change on 3a7390ed passed 79 tests and the 48-run steering
exercise. Both clean copies verified and all six edits prevented
publication. The timings above used nine-run projects on the B98
branch. They do not include a second walk of earlier batches.
The private small-outputs-2027-01-01 archive retains raw logs, the
old implementation and the integration bundle.
