# B95 · Read a saved validation design with fewer Git calls

## Before changing the reader

The [saved comparison task](b93-comparison-guide.md) on 9075d4f5
recovers the validation question with seven Git calls on each B42
pilot. The reader fetches the validation definition twice, once to
validate it and again when reconstructing the matrix. Test a shared
lookup for the known files while retaining all validation. Aim for
five calls on the pilots. No persistent cache, new format or API.

Keep the exact evaluation commit, project identity, input links,
explicit regular-file and byte limits, optional recipe hints and full
matrix reconstruction. Refuse missing, linked or oversized designs and
changed assignments. Keep definitions independent of current edits and
of any other request. Refuse damage to scores, fits and datasets and
recover identical reports after restoring the files. Check every answer
and the full before and after Python reports. Include all three archived
Git projects with the independent B93 pins. Use stable input copies and
a private database for managed tests.

Compare the prior and candidate matrix readers and the two B93 direct
Python controls in one process. The lookup control recovers labels from
Git. Prepared Python already knows them. Both verify the measurement
and input trees. Use the same comparison and answer encoding as B93.
Measure from method invocation through encoding, excluding imports,
setup and writing any reader. Use a warmup and all 24 permutations
with file digest caches cleared before each call. Repeat in reverse
project and permutation order. Keep raw elapsed nanoseconds.

Run on CPU 4, 6, 8 and 10 with one math thread, CUDA hidden, 4 GiB
and no swap. Record Git counts outside timing. Require all answers
to match exactly, two fewer Git invocations per pilot and no slowdown
above 10% on any pilot in either order to adopt the change. Report
the stronger requirement of at least 10% less median time than both
direct controls on both passes per project separately. If a check
fails, retain the measurements and diagnose it before shipping.
No human time or GPU study outcome is inferred.
