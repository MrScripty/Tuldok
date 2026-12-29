# B36 · Does the same reading get worse on more than one outcome?

## Checks before implementation

At ed4ec979, `cases --pair-seeds` finds actual recurring regressions
on one outcome. `--also-metric` permits multiple rankings only for a
single pair of models. The first row of a ranking can be an improvement.
A researcher combining the two modes manually has to recheck the
same producers for each outcome and join readings by case and group.

Support up to eight directed outcomes on one verified set of current
pairs. Check all outcomes together, require matching observed case
and full group keys, preserve the single-metric result and expose
independent pages and the overlap before truncation. For each reading
strictly worse on every seed on the first metric, distinguish worse on
every seed, better on every seed, all tied and mixed on each additional
metric. Retain per-seed evidence on the primary page. Check opposite
directions, mixed groups, missing observations, nulls, ties, duplicates,
pagination, stale inputs and shared ancestry. Report descriptive counts.
Do not treat seeds as independent test cases or infer causality.

Rebuild the three B35 validation studies from their retained bundles in
fresh storage with PostgreSQL 16, CPU PyTorch, hidden CUDA, at most two
workers, one math thread each and a 3 GiB limit. Select the two declared
arms, seeds 17 and 29 and all directed metrics in definition order.
Check every result against prior measurements. Require independently
computed case keys, ranks, differences within 1e-9, producer IDs, CLI
and local Python agreement. Rotate the primary metric for correctness,
including cases with no losses. Require zero builds from reading.

Time one complete diagnosis with 50 readings per metric in a running
client. Include finding the fit and evaluation IDs from the subject
selection, reading verified results, calculating losses and overlap
and encoding a common answer. Compare separate current Tuldok calls
with a shared read, the B10 direct Python index and local MLflow
artifacts with SHA-256 checks. Exclude one-time registration and report
its cost separately. Neither indexed control verifies live checkout
freshness. Use the B28 reader environment with SQLite, one CPU core
and no network. Collect baseline before editing. After implementation
rotate method order over eight rounds after warmup. Require a 2× median
improvement over separate calls on each six-metric project. Keep the
one-metric decoder as a control. Only claim a timing win over alternatives
for at least 10% less median time than the fastest. These are automated
small-project measurements. Human time and GPU performance remain open.
