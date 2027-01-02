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
