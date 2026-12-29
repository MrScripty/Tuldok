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

## Results on December 29, 2026

At 52d7b98f the [cross-seed report](../../contracts/script-v1.md#find-readings-that-regress-across-seeds)
matched the digest-checked raw scores and all 12 fit and evaluation
pairs exactly. All 27 products had the same IDs before and after
inspection. The 12 results files repeated every previous measurement.
Rotating all 13 directed metrics through the primary position gave the
same standalone rankings, signs, hidden counts and producers. CLI JSON
and Python matched at limits 1 and 50. Checked terminal output for
every metric and confirmed zero remaining builds on all three projects.

* Local attention lost on both seeds in 2 of 32 decoder windows.
* The gated flow model lost on energy distance in 6 of 10 character
  classes. Classes 3, 5, 7 and 8 also lost on mean squared velocity
  error. Classes 0 and 1 had mixed changes on that outcome. Seven
  classes lost on velocity error overall. Agreement and the three
  reference or noise controls tied on the six energy losses.
* Scatter had no repeat losses on any one of the six plume metrics
  across 12 scenes. A worse response for scene 20 on seed 17 alone
  would have led to a different diagnosis.

These validation cases are ungrouped. Tests exercise multiple groups,
opposite directions and ties. Seven older comparisons caught a
colliding helper name during implementation. After renaming it, all
72 tests in the recurring cases, seed pairs, project case inspection,
uncertainty and project v1 suites passed on the private database.

### Median milliseconds per full diagnosis

| Project | Separate | Per pair | Cross-seed | Python | MLflow |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 46.36 | 46.18 | 30.91 | 0.61 | 57.90 |
| Flow | 238.95 | 54.90 | 33.02 | 0.99 | 54.35 |
| Plume | 313.59 | 82.91 | 58.62 | 1.22 | 71.32 |

Separate uses one current comparison per metric per seed. Per pair
uses B35 once per seed. The two controls and both comparison methods
use the same independent Python aggregation. Cross-seed opens the
local v1 reader once and computes the whole answer. Timings include
encoding the common answer. Each diagnosis retrieves every loss up
to a limit of 50, the per-seed scores, producer IDs and overlap counts.

The 7.2× and 5.3× reductions against separate calls clear the target.
Against the stronger per-pair workflow they shrink to 1.66× and 1.41×.
The indexed Python control wins all three timing comparisons. MLflow
used 3.19.0 skinny with local SQLite. Registering the three projects
cost 8.26, 3.99 and 3.89 seconds including first initialization versus
0.19, 0.15 and 0.13 ms to write Python indexes. Both start from the
same prepared list of runs. Neither control checks the live project.

The [eight rounds](b36-timing.json) include both builds of the reader.
Earlier separate medians were 41.85, 932.88 and 191.79 ms. The large
drift between batches makes direct before/after timing unreliable.
Ratios above use only the interleaved methods in the final batch.
The baseline is also faster than the new reader on some individual
requests. No general speed or human usability claim follows.

### Reproduction

Follow [B35 setup](b35-current-metrics.md#replay) with the same three
bundles, directory names, CPU limits and isolated PostgreSQL. Rebuild
once and keep the database and projects fixed. The private
case-regressions-2026-12-29 archive contains the verified exports,
bundles, exact commands, scores, CLI captures, reader.txt and scripts.
Use Python 3.12.3 with those reader dependencies on CPU 8 and the
checkout on PYTHONPATH. In a fresh directory beside projects/, run
bench.py before with the B35 archive directory as the second argument
at bf9c9ee5. Switch the reader to 52d7b98f and run bench.py after
with the same argument, then verify.py. The scripts use fresh timing
and check directories. The historical database paths in the archived
index are specific to the original temporary workspace.
