# M17 · Bound the scratch space for numerical weight changes

## Decision before modifying the scanner

[M15](m15-changed-tensors.md) found that the fastest direct control
measured changed decoder weights in about half the time of the NumPy
scan. At 8503b989 each worker uses four 262,144-element float64 scratch
arrays. Try reducing 65,536 elements at a time inside the same file
reads. Reuse converted values for the difference and avoid materializing
products for inner products. Keep one optional helper, stable merge
order, no BLAS thread pool and the same input verification.

Keep coverage, metadata, nonfinite counts and undefined fields. Compare
each reported scalar with independent controls within 1e-10 relative
or 1e-12 absolute. Floating reductions may change low bits. Check mixed
precision, tails, sparse changes, extreme values, exact matches, indexed
shards and serial versus parallel results. Limit explicit scratch to
2 MiB per worker. Use the 20,029,440-element checker on BF16, FP16
and FP32 and repeat both changed and equal billion-element BF16 trials
with eight versus nine shards, below 128 MiB peak RSS per scan.

Use the [M15 comparisons](m15_drift.py) with fresh processes for
forward and reverse orders, CUDA hidden, CPUs 4 and 6, one math
thread per worker, 4 GiB and no swap. Compare the old and new scanner
with the two mapped controls in all 24 orders after warmup. Keep
the changed decoder, equal decoder and raw versus EMA image tasks.
Include all tensors, open and close, worker startup and join. Exclude
imports, oracle construction, report verification and client code
preparation. Keep the M15 adoption threshold of 10% lower median
time on the changed decoder in each series with no other median
slowdown above 10% in both series. Report misses. If this fails keep
the experiment separate from the release.

For the complete offline task include locating and verifying the
two selected runs twice, scanning all tensors and returning per-layer
and total changes with origins. Use the released and revised Python
API and the M16 direct capture with the faster M15 mapped method
from the forward changed comparison. Clear digest caches per method.
Use a warmup then all six permutations per series, reversing the
second series. Verify every answer. Seek at least 10% lower median
elapsed time than direct in both series for a competitive result.
A scan-only improvement cannot establish that result. Keep the
original scans, raw observations and workstation limitations.

## Decision on 1 January 2027

Keep the smaller reductions at f7543051. Scratch for the largest
piece fell from 8 to 1.5 MiB per worker, excluding input bytes and
partial sums. The revised decoder scan beat the prior
reader in all 48 measured pairs. The saved operation won 10 of 12
pairs against its previous version. **The direct client remained
faster on the complete task.** This misses the competitive target.

Median elapsed milliseconds per order follow. The final row uses
the faster forward mapped reader with the same tree verification
on both sides. All other rows measure the scan with files supplied.

| Task | Prior | Revised | Mapped einsum | Mapped blocks |
| --- | ---: | ---: | ---: | ---: |
| Local vs full attention | 430.23 / 343.38 | 243.62 / 201.33 | 323.79 / 249.65 | 198.23 / 156.01 |
| Same weights at different save intervals | 102.75 / 115.06 | 94.41 / 107.24 | 58.48 / 99.27 | 62.12 / 74.91 |
| Image weights vs EMA | 9.57 / 9.58 | 6.91 / 6.84 | 7.60 / 9.92 | 5.63 / 8.26 |
| Saved local vs full including verification | 784.12 / 688.85 | 606.25 / 577.24 | — | 565.40 / 536.06 |

The revised NumPy reader reduced changed scan time by 43.4% and
41.4%. Locating both recipe outputs, verifying the trees, measuring
changes and checking the trees again took 22.7% and 16.2% less time
than before, still 7.2% and 7.7% longer than the direct control.
The latter assumes a trusted layout, finite FP32 data and known
recipe names. Its aggregate reconstructs dot products from the
per-layer norms and cosines for these fixtures. Neither path includes
client preparation or human selection time. The shared desktop had
other work, including tests on separate CPUs during the reverse
series. These measurements do not establish user productivity.

All 642 answers including warmups agreed within the specified
tolerances. The changed and equal decoder comparisons each covered
132 tensors and 50,563,072 parameters per side. The L2 distances
were 7.791764858681 and zero respectively. Raw vs EMA
compared 1,399,568 values and gave 0.666935145495. All 1,274
[storage type comparisons](m17_types.py) matched the prior reader.
These include lengths just below and above a reduction boundary.
All 1,721 entries in the two input checksum lists verified before
and after. Raw [scan and saved timings](m17-times.jsonl) retain
warmups, order and individual durations.

## Coverage and memory

The [synthetic checks](m17-scale.jsonl) returned complete coverage,
zero unread tensors and exactly the analytical L2 distance in all
twelve runs. Every row compares 77 tensors in independent processes.
Time includes NumPy import in these fresh processes. Peak is the
larger process high-water mark. No model of this size was trained
for the memory test.

| Values per side | Type | Files per side | Distance | Seconds | Peak MiB |
| --- | --- | --- | ---: | ---: | ---: |
| 20,029,440 | BF16 | 1 / 1 | 2740.627665 | 0.26 / 0.25 | 39.56 |
| 20,029,440 | FP16 | 1 / 1 | 2740.627665 | 0.28 / 0.29 | 39.67 |
| 20,029,440 | FP32 | 1 / 1 | 2740.627665 | 1.34 / 0.27 | 42.18 |
| 150,000,000 | FP32 | 4 / 5 | 7500 | 2.28 / 2.43 | 44.18 |
| 1,000,000,000 | BF16 | 8 / 9 | 19364.916731 | 12.38 / 8.98 | 44.10 |
| 1,000,000,000 equal | BF16 | 8 / 9 | 0 | 3.68 / 2.97 | 41.34 |

## Repeat

Use the M15 Python environment and set ARCHIVE to the parent of
the checkpoint-lineage-2026-12-29 and checkpoint-restart-2026-12-30
archives. The [driver](m17_drift.py) uses the M13 oracle, M15
controls and M16 selection. Set TMPDIR to a private directory
with at least 16 GiB available on a local filesystem.

```bash
set -eu
plan=docs/plans/single-computer-ai-research
export PYTHONPATH="$PWD:$PWD/tests:$PWD/$plan" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
measure() {
  systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 4,6 python "$@"
}
prior="$TMPDIR/prior.py"
git show 8503b989:tuldok_project/inside_weights.py > "$prior"
measure "$plan/m17_drift.py" "$ARCHIVE" "$prior" forward > "$TMPDIR/forward.jsonl"
measure "$plan/m17_drift.py" "$ARCHIVE" "$prior" reverse "$TMPDIR/forward.jsonl" > "$TMPDIR/reverse.jsonl"
measure "$plan/m17_types.py" "$prior"
scan() { measure scripts/check_weight_comparison.py --scan numpy --runs 2 "$@"; }
for dtype in BF16 F16 F32; do scan --dtype "$dtype" --parameters 20029440; done
scan --dtype F32 --parameters 150000000 --shards 4
scan --dtype BF16 --parameters 1000000000 --shards 8
scan --dtype BF16 --parameters 1000000000 --shards 8 --identical
```

The eight M16 test selections passed all 164 tests on a private
PostgreSQL 16 cluster with CUDA hidden. The new test first found
8,388,608 allocated scratch bytes in the old reader. It also checks
changes across a block boundary, a short mixed BF16 and FP16 tail,
a late infinity and a NaN. The private weight-reductions-2027-01-01
archive retains the original logs and input checks.
