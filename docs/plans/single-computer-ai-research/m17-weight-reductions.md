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
