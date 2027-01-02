# R64 · Stop following a growing product during verification

## Decision before changing the reader

The M20 diagnostic on 2d170cff timed 24 saved decoder comparisons,
alternating the order of fresh and retained process caches. The
initial selection and verification took a median 70.1% of the call
with an empty digest cache. With digests available it took 0.2%.
Both scans checked complete products including optimizer states.

At 2e30d7d9 ordinary verification reads until EOF. A concurrent
append can keep the reader busy even though the changed file will
eventually fail. The capture and file pin paths have their own limits
which may be much larger than the selected file. Append a finite
tail during a private read. Require rejection after at most the
original length on a growing regular file. Reject short reads that
end prematurely, tolerate partial progress and check descriptor
identity on both sides. Never cache a failed read or publish partial
evidence. Refuse oversized captures before allocating or reading
the file. Preserve valid zero-length files, optional captures,
process cache rules, all recorded digests and the complete tree
checks before and after a comparison.

Use the two trained M15 decoder products, including all saved
checkpoints. Establish a baseline before editing. Verify both
against the retained manifest in each round, clearing the process
cache first. Include parallel read-ahead in the time. Check both
trees again with cached file digests and report that separately.
Check the source archive before and after. Compare old, bounded
1 MiB, bounded 256 KiB and bounded 64 KiB updates on the same
four logical CPUs (2, 4, 6, 10), 4 GiB without swap, CUDA hidden,
one math thread, Python 3.12.3 and a warm filesystem. After one
warmup use three cycles of the four rotations of 0 1 3 2. Repeat
with reversed orders in a second process. Time wall and process
CPU. Keep the safety change regardless of speed. Change the chunk
size only with at least 10% less median first-pass wall time than
both 1 MiB methods and at most 10% more CPU than the old method in
each series. If both qualify prefer the lower worst wall ratio.
These are verification costs only. Keep competitive conclusions open.

## Separate the first read from the retry

PR 774 already bounds each pass in its change to verify the first
file again after prefetch. Keep that implementation. Our independent
per-read experiment supports preserving 1 MiB chunks. Neither
smaller size saved 10% in either series. The [local trial](#first-pass-timing)
is separate from the change below.

On a private copy of the M15 decoder pair, append 8 MiB to step
16 of the local decoder after the first descriptor check. Verify
the public saved comparison refuses before any numerical scan.
The original 2e30d7d9 reader consumed 615,303,645 bytes twice.
On a7d9df78 (PR 774) the first read stopped at 606,915,037 bytes,
but the ordered walk then read all 615,303,645 bytes. Repair by
removing the appended bytes and require exactly the clean report.

Prevent that second read independently of the first-pass limit.
Remember the original identity of failed parallel reads for this
operation only. If the walk reaches the same path and its identity
differs, refuse before reopening its payload. If the identity
matches, allow the normal retry. A speculative failure on a path
outside the requested tree must not invalidate the requested result.
Cover both cache tiers, growth, equal-size changes, unchanged
transient failures, new checks after repair and both combinations
with PR 774. No persistent failure entries. Repeat the same
comparison orders with the two production readers and standard
chunk size to check for regression. Flag 10% slower first verification
in both orders. Keep both integrity walks.

## Results on 2 January 2027

The [fault trial](r64_growth.py) stopped a numerical comparison
before the scan in all four configurations. Truncating only the
injected tail restored the complete answer on the next call. The
table gives actual descriptor offsets after each attempted pass
over the damaged checkpoint. No original archive was edited.

| Reader | First pass in bytes | Second pass in bytes |
| --- | ---: | ---: |
| 2e30d7d9 | 615,303,645 | 615,303,645 |
| With retry check (44a943aa) | 615,303,645 | No second read |
| With first-pass bound (a7d9df78) | 606,915,037 | 615,303,645 |
| Both checks | 606,915,037 | No second read |

Read-ahead now retains the original stamps of files that failed
to hash. Only a later request for one of those paths checks its
stamp against the failure. An unchanged file can still be read.
Tests also cover equal-length changes, both cache tiers and a
failure outside the selected tree. As before, this requires stable
storage with reliable Linux file stamps. It cannot prevent an edit
after the last check or give a snapshot of concurrent writes.

### First-pass timing

Median elapsed milliseconds on the same M15 pair, with references
already supplied. Fresh means an empty process digest cache. The
filesystem was warm in both conditions. Each cell gives forward /
reverse order. The [driver](r64_products.py) times selection and
verification. It excludes the independent numerical scan.

| Reader | Fresh | Repeat |
| --- | ---: | ---: |
| Prior | 332.76 / 531.13 | 0.349 / 0.580 |
| Retry check | 358.68 / 565.35 | 0.339 / 0.614 |
| First-pass bound | 353.42 / 550.56 | 0.371 / 0.565 |
| Both checks | 346.90 / 538.87 | 0.344 / 0.582 |

The retry check added 7.79% and 6.44% in isolation. With the
first-pass bound, times fell 1.85% and 2.12% relative to that
bound alone. Neither comparison reached the regression threshold.
The 10-second CPU pressure average rose from 0.05% to 25.99%
across the two series. These results support no speed claim.
All 208 selections, including repeats and warmups, matched the
expected producers and tree identities. Each value in the [raw
records](r64-times.jsonl) gives the first and repeat pair of
elapsed and process CPU nanoseconds. Exclude round zero.

The preliminary independent length experiment used different code
from a7d9df78. On 1 MiB, 256 KiB and 64 KiB updates, first-pass
medians were 471 / 272, 482 / 296 and 512 / 304 ms respectively.
The original reader took 486 / 291 ms. Keep that trial separate
from the table above. Its patch, observations and 403-test log are
in the private archive `product-reads-2027-01-02`. Only the retry
check belongs to this change.

## Reproduce

Use a disposable checkout at a36e5efa, which includes the retry
change and both drivers. Use a separate
private WORK directory outside Git. Set EXPORT to the trusted
checkpoint-lineage-2026-12-29/outputs directory after verifying
the archive. The fault driver makes its own disposable copy.
Use the [M17 packages](m17-weight-reductions.md#repeat). The
following commands use Bash.

```sh
set -eu
plan=docs/plans/single-computer-ai-research
export PYTHONPATH="$PWD:$PWD/tests:$PWD/$plan" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export TMPDIR="$WORK" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
measure() {
  systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 2,4,6,10 python "$@"
}
f=tuldok_project/integrity.py
git show 2e30d7d9:"$f" > "$WORK/old.py"
git show a7d9df78:"$f" > "$WORK/bounded.py"
tree=$(git merge-tree --write-tree a7d9df78 44a943aa)
git show "$tree:$f" > "$WORK/combined.py"
measure "$plan/r64_growth.py" "$EXPORT" "$WORK/old.py"
for order in forward reverse
do
  measure "$plan/r64_products.py" "$EXPORT" "$WORK/old.py" "$order" \
    "$WORK/bounded.py" "$WORK/combined.py"
done
```

Repeat the fault command in an isolated a7d9df78 checkout with
the combined reader installed, using that checkout on PYTHONPATH
and bounded.py as the prior reader. The combined reader and its
test module matched the Git merge result byte for byte.

Both configurations passed the following checks with a private
PostgreSQL 16 cluster and the M17 CPU environment. The candidate
passed 284 tests and the combined reader passed 288. Both use
fresh test databases. Ruff passed on the changed Python files.
All 128 source archive entries verified before and after the trials.

```sh
python -m unittest test_tuldok_project_weights test_tuldok_project_saved_products \
  test_tuldok_product_diff test_tuldok_project_integrity test_tuldok_project_offline_evidence_v1 \
  test_tuldok_project_saved_cases test_tuldok_select_products \
  test_tuldok_project_cli.EntryGuide.test_first_screen_offers_parseable_routes_before_the_full_list \
  test_tuldok_project_offline_local_input_pin test_tuldok_project_run_input_parity \
  test_tuldok_project_shared_inputs test_tuldok_project_snapshot test_tuldok_diagnose_products
```
