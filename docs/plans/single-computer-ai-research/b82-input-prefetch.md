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
## Follow-up protocol before changing the schedule

The initial two-worker reader missed the two-CPU threshold on four
of six comparisons with the existing reader. The plume pilot includes
four evaluation trees of about 8 MB each. A score read can start
its own worker pool while the two new workers are still busy.

Test a shared queue with one helper on two CPUs. The caller reads
scores serially while the helper is active and takes remaining
input work when it finishes. Reuse the same file limits and full
verification. Compare the revised schedule against the released
reader and both direct methods again, using the same driver, CPU
limits and thresholds. Preserve the first trial. Treat results
as exploratory because the earlier timings informed the change.
Do not attribute differences between trials to the worker count
alone. Check the combined change for a slowdown over 10% on one
CPU and for exactly matching answers. If the two-CPU target is
missed, retain both trial revisions separately from released code.
## Checkpoint coverage protocol

A phase trace in the queue trial found large fit states two directories
below each decoder and image fit. They could only enter the final
walk. Test whether including nested files reduces residual input time.
Keep the one-helper schedule, score path and bounds on selected bytes,
files, number of runs and entries examined per run. Include files
of 512 KiB to 128 MiB across at most two nested directories of depth,
opening each level relative to a checked directory without following
links. Check replacement of an intermediate directory, unavailable
workers, nested cache reuse and refusal after replacement.

Repeat the same B78 comparisons with the same unchanged criteria
on the three pilots. Instrument separately and require smaller median
time in the final input phase for decoder and images than the earlier
queue in a matched alternating check. The uninstrumented comparisons
remain the release criterion. An internal win requires 10% lower
median elapsed time than released on each pilot in both orders
without a single CPU slowdown over 10%. Report the 10% competitive
target separately. Keep exploratory claims narrow. These same
pilot fixtures informed the design.
