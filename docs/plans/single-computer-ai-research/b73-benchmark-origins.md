# B73 · Which evaluations share a fit or use different inputs?

## Protocol before implementation

At 03526335 a researcher can verify a benchmark export and read its
input graph. The graph alone leaves the researcher to group scores
by fit, distinguish a repeated evaluation from a different fit with
identical output bytes, and compare training and evaluation inputs.
Test one offline CLI and Python operation on one or two trusted v2
exports of the same project. Select the benchmark by name. Keep
different subject sets visible. Verify the complete recorded chain
of each selected run and check both inventories again before returning.
Support a separately recorded inventory digest per copy.

Report repeated evaluation IDs separately from multiple evaluations
using one fit. Group distinct fit IDs with identical output trees.
For each direct input name at evaluation and fit time, group subjects
by complete producer tree digest and selected output key. Surface
missing roles. Preserve exact source IDs, commits and edges, including
nested upstream history. Fail on missing fits, conflicting histories
for the same run, unavailable inputs, damaged selected trees or
metadata drift. Keep unrelated payloads out of scope.

These observations concern recorded links. They cannot prove equal
examples, matched Git declarations, model equality, independent fits
or correct evaluation. Different output keys can name different splits
of the same dataset. A saved tree can include logs and previews.

## Comparison before timing

Use the three [B42](b42-saved-inputs.md) CPU exports and the linked
W19 JEPA study and replay from [B72](https://github.com/MrScripty/Tuldok/pull/643).
Use one export per B42 study and both W19 copies together. Start from
directory, inventory digest and benchmark name. Include locating all
scores, finding producers, verifying selected trees, identifying reuse
and comparing role assignments through encoding the answer. Compare
the API with the existing benchmark traces grouped in Python and with
two direct Python readers using the same tree digest. Give direct
readers the trusted schema and complete acyclic graphs. Check inventory
bytes and membership twice. Test both sequential and shared parallel
hashing. Require equal run IDs, SHA-256, assignments and groupings.
Test damage and shared fits separately with disposable fixtures.

Use a persistent CPython 3.12 process on Linux CPUs 4,6,8,10, CUDA
hidden, one math thread, 4 GiB memory, no swap. Keep filesystem caches
warm. Clear the file digest cache before every call. Take one warmup
and all 24 method orders per task. Keep every timing and report median
milliseconds. Require at least 10% less median time than the faster
direct reader for a competitive advantage, separately for each task.
Report the comparison against grouping existing traces separately.
Exclude interpreter startup, preparing controls, writing code and
training. This measures software time for one diagnostic task.
Independent researcher outcomes remain open.

## Additional question before timing

The first audit found zero matching fit trees in the W19 replay,
although all 24 evaluation trees matched their original subjects.
In one inspected fit the probe file matched but training logs differed.
Add an optional relative file selector for the subject recipes. Collect
its SHA-256 during full verification and group distinct run IDs with
the same file bytes. Also group distinct matching evaluation trees.
Require the file to exist in every subject fit, reject invalid names,
and keep missing files separate from a finding of no matches.

Include this question for all methods in the timing above. Use
model.safetensors for decoder and plume, ema.safetensors for character
flow and probe.safetensors for JEPA. Let direct readers collect file
hashes during the same walk. For existing traces use the public
file verification call with the process cache still warm within each
request. Verify each digest independently from raw file bytes outside
timing. This tests one exact file per fit, including its header.

## Follow-up before changing verification order

At 03157ddb the JEPA audit median was 97.713 ms against 77.714 ms for
direct parallel verification. The first group of 16 trees contained
only evaluations. The 64,144,878-byte training archive in the next
group could not overlap those reads. Test up to 64 selected trees per
group while capping speculative work at 1,024 pending files. Leave
the authoritative ordered walk unchanged. Verify that damage past a
prefetch limit still fails and nested links still fail. Use the same
B73 driver and limits. Keep both series. The direct controls retain
their original uncapped scheduling. The existing trace API will share
the updated reader. Repeat the original schedule once and the proposed
one twice after the regression tests exit. Require at least 10% lower
JEPA audit median in both repeats relative to the new original-schedule
measurement and report any slowdown above 10% on the three other
tasks. This secondary check is about scheduling, separate from the
competitive threshold. The host is shared.
