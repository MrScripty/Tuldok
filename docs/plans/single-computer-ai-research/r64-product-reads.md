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
