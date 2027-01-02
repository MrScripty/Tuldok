# M21 · Can weight results outlive their attribution?

## Before the change

The saved weight API on b82347c1 checks the selected trees before
and after a scan. It rechecks pinned inventory bytes after each
walk. Test whether the last walk can return a report for an outdated
project when a writer changes an unpinned inventory. Also test a
change to directory membership with the inventory bytes pinned.
Use real sharded BF16 and FP32 files in disposable exports, changing
the copy as the last run check finishes. Keep both selected models
unchanged. Require a refusal through Python. Test shared directories,
separate directories and both sides of the pair. Keep the CLI and
Python contract, existing error for a changed pin, and no extra
tree hashing or reading unrelated payloads. This covers changes
visible at recheck. Offline transfers still need stable storage.

## Verification cost

Use the trusted [M16](m16-paired-verification.md) local versus full
attention decoder pair. Check the R14 file list before and after.
The exports contain checkpoint state beyond the selected models.
Resolve both recipes, verify the two complete trees, compare every
tensor using NumPy and verify the trees again. Measure the initial
selection and verification together, the numerical scan, final
selection and verification and the full API. Compare every answer
to the old report with both origins, and tensors and totals to
[M13](m13-numerical-drift.md) at 1e-10 relative or 1e-12 absolute
tolerance. Verify the 132 tensors and 50,563,072 values per side.

Run both versions in one Python 3.12 process, restarting for a
second series with the opposite order. Hold the scanner fixed.
Alternate which version goes first for ten pairs after one warmup
pair. Clear the process file cache for each version, then repeat
immediately with its verified digests available. Keep all times,
including process CPU. Exclude imports and correctness checks.
Report any median elapsed regression over 10% in both series.
Call initial verification the dominant cost for a given cache state
only if its median fraction exceeds half in both series. This
profile cannot establish a competitive win. Use four logical CPUs
(2, 4, 6, 10), one math thread, warm local storage, CUDA hidden
and 4 GiB without swap. Repeat the correctness checks with any
pending changes to verification and the weight scanner separately
from the measurements.

## Follow-up before isolating the repeated checks

The initial two series revealed a repeat slowdown above 10% on
both passes. In both, the difference in median scan time exceeded
28 ms. The scanner source was identical. The median initial and
final checks were each under 1.1 ms in all repeat groups. This
does not rule out interference, a persistent scheduling effect or
a change in verification cost.

Use the same decoder files, selection, four CPUs and loaded process.
Measure selection and both full tree walks using the verified cache,
with the scan omitted, to isolate the work affected by this change.
Use blocks of 50 calls to the pair reader after an untimed warmup.
Use two labels for each implementation and all 24 permutations of
the four labels. Repeat with order reversed. Check every pair of
returned origins. Estimate the extra time for two checks as twice
the difference between implementation medians per call. Report
elapsed and CPU milliseconds. Compare with the observed repeat
gap, without treating the subtraction as an explanation.

Repeat full warm comparisons for the same 24 orders with two labels
per implementation in a fresh process, warming each label first.
Clear no digests inside that series. Compare the differences between
identical implementations as well as between implementations. Keep
all results whatever the outcome. Retain the correctness fix even
if more performance work is needed.

## Results on January 2

**The old reader returned the original project ID after the
inventory changed during the final run check.** With the manifest
pinned it also accepted a new directory appearing on either side
of a two-export comparison. All three tests failed on b82347c1.
The revised reader at 38c43dd5 checks both memberships and
inventory records again after each pair of walks. Identical bytes
within a pass reuse the parsed inventory. A caller-supplied digest
is checked on each read. No new output walks are needed.

### Where did the time go?

In the [two series](m21-times.jsonl) the initial tree checks and
selection dominated with cleared process digests, taking 63.3% and
59.5% of the current end-to-end time by median fraction. Repeating
the comparison in process with verified digests reduced those
fractions below 0.2%. On repeat, numerical scanning dominated.

Medians in milliseconds follow. Initial and final include selection.
Wall time and process CPU cover the complete API. Column medians
need not sum to the total. Each row uses ten observations.

| Order | Cache | Reader | Initial | Scan | Final | Wall | CPU |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Forward | Cleared | Prior | 486.99 | 299.92 | 0.63 | 789.70 | 1434.22 |
| Forward | Cleared | Current | 466.03 | 294.06 | 0.64 | 802.95 | 1438.28 |
| Reverse | Cleared | Prior | 594.12 | 345.16 | 0.70 | 931.76 | 1619.03 |
| Reverse | Cleared | Current | 565.35 | 392.47 | 1.03 | 949.40 | 1669.34 |
| Forward | Repeat | Prior | 0.45 | 277.90 | 0.65 | 279.26 | 314.08 |
| Forward | Repeat | Current | 0.47 | 306.87 | 0.67 | 308.23 | 312.46 |
| Reverse | Repeat | Prior | 0.49 | 358.36 | 0.75 | 359.96 | 377.20 |
| Reverse | Repeat | Current | 0.78 | 431.11 | 1.03 | 432.89 | 422.81 |

The first reads were 1.7% and 1.9% slower. Repeats were **10.4%
and 20.3% slower**, crossing the reporting threshold twice. The
ten-second CPU pressure reading rose from 5.37% at the start to
22.26% between series and 31.95% at the end. These observations
do not identify the cause of the slowdown.

### What did the extra checks cost on their own?

With digests available, two checks added an estimated 0.094 ms
in forward order and 0.047 ms in reverse order. The corresponding
CPU differences were also 0.094 and 0.047 ms. Each estimate uses
48 block averages per implementation with 50 calls per block.

The [follow-up](m21_repeat.py) repeated full warm comparisons under
lower host pressure. The old and new medians were 309.94 and
314.24 ms elapsed (+1.4%), 378.97 and 379.05 ms CPU. The two
labels for the same old reader differed by 7.28 ms elapsed, and
the two labels for the new one differed by 1.89 ms. The earlier
large regression did not repeat. These runs do not establish a
precise overhead or exclude a slowdown under contention. Keep
the extra checks. For cold comparisons, profile hashing the
two retained checkpoint states separately from the two model
files before making more changes to tensor arithmetic.

### Replay and coverage

All 88 initial answers including warmups matched the original
report and the independent numerical checks for every tensor and
the total. The follow-up checked every origin and every full
report. The five pinned comparisons in [M18](m18-inventory-pairs.md)
also matched their recorded fingerprints. The 182 selected tests
passed on the branch. A local integration with PRs 774, 777 and
776 passed 190 tests, the two decoder cache conditions and all
five pinned comparisons. These integrations were excluded from
the measured series.

Use the trusted R14 outputs at ROOT, Python 3.12.3, CPU PyTorch
2.14.0, NumPy 2.3.5 and SafeTensors 0.8.0. Verify the containing
archive against its SHA256SUMS before and after. Use a private
TMPDIR. From this checkout run

```sh
p=docs/plans/single-computer-ai-research
git show b82347c1:tuldok_project/saved_products.py >"$TMPDIR/prior.py"
export PYTHONPATH="$PWD:$PWD/tests:$PWD/$p" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
function measure_pair() {
    systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
        nice -n 10 taskset -c 2,4,6,10 python "$p/m21_$1.py" "$ROOT" "$TMPDIR/prior.py" "$2"
}
measure_pair profile forward
measure_pair profile reverse
measure_pair repeat walk
measure_pair repeat scan
```

Each timing pair is elapsed and process CPU nanoseconds. Exclude
pair or block zero. Divide block totals by size before taking
medians. In the follow-up pool both labels of each implementation
within a series. Compare initial fractions per answer before
taking the median.

Combining the same three branches and the separate page verification
fix in PR 780 at 9c1eb7a7 passed all 47 offline copy, product index
and integrity checks. Both decoder cache conditions passed the
numerical checks again. All 128 archive entries verified before
and after. The private weight-origins-2027-01-02 archive retains
the logs, CPU pressure samples, exact report hashes and revisions.
