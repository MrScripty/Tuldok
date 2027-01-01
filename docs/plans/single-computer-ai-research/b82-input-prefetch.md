# B82 · Can verified comparisons use both CPUs earlier?

## Protocol before implementation

[B78](b78-overlap-inputs.md) joined a worker reading the largest
dataset file before starting the other inputs. On the three pilots,
each dataset also has other files and the four fits can each have
several files. Compare a bounded head start on large input files
across the dependency graph with the released reader at 2a988865.
Keep the complete verification after reading scores. The hint can
only populate the process cache. It must never accept a tree.

Use only recorded dependencies after inventory validation and any
digest check. Limit the number of workers, files, directory entries
and bytes, skip single-CPU work, avoid symlinks and stop workers on
exit. Cover unavailable workers, changed files, bad inventory, shared
dependencies and failure during the foreground read. Keep ordinary
descriptive requests unchanged. Check exact F8 reports on both
64-evaluation copies.

Use the [B78 driver](b78_replay.py) unchanged with original B42
exports and disposable copies. Match the [B72 task](b72-verified-seeds.md)
and its limits. Include both direct methods, including the one that
checks the entire dataset concurrently. Require exact results for
every run, refusal on damaged evaluation, training and dataset files,
and agreement after repair. Verify source checksums before and after.
Use two logical CPUs 4 and 6, 4 GiB without swap, no GPU, one math
thread, warm filesystem and fresh digest cache on each request.
Warm each method once and run all 24 orders, then reverse orders
and projects. Record raw times including warmups. Exclude warmups,
setup and interpreter startup when calculating median elapsed time.

Require at least 10% less median time than the existing reader in
both orders per pilot. Treat each miss as a miss. Report the same
criterion against the faster direct method independently. Measure
one CPU separately to detect slowdowns over 10%. Keep prototypes
that miss the release criterion in a private bundle for diagnosis.
Do not infer human time or reference-scale acceptance from pilot
performance. Retain the runner, exact revisions and all results.
