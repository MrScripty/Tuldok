# B66 · Find the inputs behind a group of scores

## Decision before implementation

Use the [B57](b57-shared-inputs.md) exports on the same Linux
workstation with cf0916c6 as the reference. The question is which
fits and datasets produced the recorded evaluations. Locate the
benchmark runs in each supplied directory, verify their entire input
graphs and return every run, digest and input edge in canonical ID
order. Give all readers the directory. Include reading products.json
to identify the scores. Exclude finding that directory, installation,
starting Python and human interpretation. This measures one part of
diagnosis. Treat the local archives as trusted, stable inputs.

In an exploratory trial with IDs supplied, one worker per tree
increased median warm times on all four exports and first-read times
on two. Keep the existing hashing schedule. At cf0916c6 each selector
scans the inventory and the final read repeats parsing, graph cycle
detection and field validation even when the original bytes match.
Avoid repeated scans and validation inside one request. Require
two independent reads including root membership, full validation on
changed bytes, no retained metadata across requests and the same
errors for changed files, aliases, ambiguous selectors and cycles.

Measure prior and current Tuldok and direct Python with the B57 serial
and parallel tree checks. Give Python one parse, indexed lookup and
a byte comparison on reread. Include the same UTF-8 JSON result
encoding on all paths. Clear the process file digest cache before
each first read, then immediately time a second complete request.
Keep OS caches warm. Use one untimed warmup order and all 24 orders
of the four methods per directory, then repeat in reverse project
and order sequence. Require exact agreement with the independent
B57 traversal and equality of both Tuldok reports including order.
Use a persistent CPU interpreter pinned to CPUs 4, 6, 8 and 10
with a 4 GiB memory ceiling, no swap and CUDA hidden. Record host
pressure and all times. Treat repeats as observations on one host.

Require at least 10% less median time for repeat inspection of
the 72-fit teacher-start export against the previous version in
both passes. Report each smaller project and first reads separately.
Flag any repeatable slowdown over 10%. For a competitive gain require
at least 10% less median time than the faster direct control in both
passes for that task. Keep that decision separate from an internal
gain. Exercise a changed upstream byte and metadata on copies. Check
both reported errors and recovery with the original bytes restored.
