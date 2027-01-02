# B106 · Can a transfer change while the reader waits for other files?

## Protocol before changes

On 60efb15c the first cache miss can start parallel hashing. The
caller looks up the digest under the identity it observed *before*
waiting for all the workers. Test whether an edit in that interval
can leave the answer marked complete. Also check whether ordinary
hashing or capture of a selected output reads beyond the original
size if another writer appends.

Use disposable copies of the three [B42](b42-saved-inputs.md)
validation exports. At the end of the first real read-ahead change
one byte in the first file of the first benchmark, then separately
in the first file of the shared dataset. Warm preceding trees to
start read-ahead on the chosen run. Require that the target digest
is already cached when the file changes. Preserve length and reset
the modification time. Keep the inventory pin and names unchanged.

Require the new reader to withhold verification of the changed run
in the same call. A fresh diagnosis must show the damage, block all
eight dependents for a changed dataset and match the clean answer
after repair. Verify regular and overflow cache behavior, worker
failure, no extra reads of unchanged files, truncation, growth and
capture limits. The contract still requires stable private storage.
This test cannot establish an atomic snapshot against arbitrary writes.

## Cost check

Repeat the [B71](b71-diagnose-exports.md) damaged-fit comparison on
the same archives. Time the old and new public readers and both direct
Python controls including the sorted JSON answer. Share the revised
hashing code with the controls. Clear process digest caches between
calls and use warm files. Require identical answers across all 24
orders after one warmup, then repeat in reverse project and method
order. Report median elapsed milliseconds and flag regressions over
10% against main. Require at least 10% lower median than both direct
controls on both passes for a competitive win. Keep correctness
separate from speed. Use Python 3.12.3, CPUs 2, 4, 6 and 10, one
math thread, a 4 GiB scope without swap, hidden CUDA and no database.
Check the original checksum lists before and after.
