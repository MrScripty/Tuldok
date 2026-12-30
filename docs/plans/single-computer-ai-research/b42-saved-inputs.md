# B42 · Which model and data should I check for one bad score?

## Before implementing the query

At c6e3df8b the offline guide follows saved links after verifying
every product. File selection requires the caller to name the runs
and paths. Use the three private [B36](b36-repeated-losses.md)
lineage copies. Start from one evaluation run ID and a trusted v2
inventory. Find the evaluation and every reachable recorded product
with exact run, revision, reference, input name, output and digest.
Check their complete trees once each. Never substitute a newer fit
of the same recipe. Refuse missing history or a changed inventory.
Avoid reading other payloads. Expose the result through the CLI,
Python and capability discovery. Protect the inventory separately.

Use all 12 evaluations. Check CLI and Python against an independent
graph walk. For each evaluation, on disposable copies, change one
byte in its own tree, its fit, the dataset and a peer fit in turn.
Require the offending run ID on each selected failure, no partial
success and no refusal for unrelated payloads. Also check incomplete
exports and scratch, adopted, malformed and cyclic inputs. Keep
all originals and reports private.

For timing, use the first listed evaluation per project, unchanged.
Give all routes the same ID. Compare the existing whole-copy check
plus a Python graph walk against a direct Python walk with the same
tree digest implementation, then interleave both with the new query.
Include inventory reads, checking the outputs and encoding the
same selected metadata. Give direct Python a trusted inventory and
no schema checks. Check exact output agreement. Collect one warmup
and nine measured rounds per method and project in rotating order.
Clear the process digest cache before each measurement. Keep the OS
file cache warm. Exclude imports, installation and training. Run
on CPU 4 with CUDA hidden, one math thread, 4 GiB and no swap.
Seek 10% less median time than the whole-copy route. Report any
lead over the direct control only at 10% or better. These automated
checks measure a specific diagnostic operation on the CPU pilots.
They cannot establish human performance or independent fits.
