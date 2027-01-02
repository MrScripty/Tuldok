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
