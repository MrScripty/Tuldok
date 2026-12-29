# B32 · Compare whole families before ranking

At 29b2f25d, compare-saved-cases on the retained W19 test evaluations
for jepa-s227 against direct-s227 returned 200 sharp and 200 ordinary
rows at the largest limit. Each comparison checked all 256 pairs and
omitted 56. Ranking before grouping loses some families and can bias
the means. W48 needs both futures together, separately for each method.

## Acceptance before implementation

Extend the existing saved comparison. Require the caller to name
the group dimension and expected levels. Average within each side,
metric, case and remaining group before subtracting or limiting.
Require equal weights, every requested level exactly once, no other
levels and complete numeric measurements on a matched panel with a
declared case count. Preserve historical definitions, metric direction,
producer checks, captured inputs, order of requested metrics and
unchanged raw reports. Distinguish means in CLI and JSON. Refuse
invalid, missing or ambiguous selections, including absent levels on
both sides. Test reversed input order, a retained grouping factor,
ties, incomplete panels, damage and limits. Execute no project code.

Compare W19 and W48 on both widths against separately calculated
per-family directions. Require every difference within 1e-9 and
identical flip IDs. Verify CLI and Python agree and no retraining is
needed. Compare coverage and returned JSON bytes at the maximum limit
with the raw path. No claim about researcher time or model ability.

## Result on December 29, 2026

The [saved comparison](../../contracts/project-folder.md#rank-case-means-over-a-complete-group)
now takes an explicit factor and the full set of levels. The W19
replication has 12 matched pairs. The [W48 intervention](https://github.com/MrScripty/Tuldok/pull/465)
adds eight cells with two objectives each. Some cells reproduce earlier
fits. These are 20 workflow checks on two saved panels, not independent
samples for a scientific comparison.

At 653635c1 the CLI and Python read the same two outcomes per pair.
With a 200-row limit the raw report omitted 56 pairs per metric.
Averaging over future with levels continue and turn returned all
128 family and method comparisons for each metric. An independent
calculation from saved forecast and target arrays matched every one
of 5,120 differences within 1e-9 and all 40 sets of family IDs where
the ranking flipped. This check shares the forecasts and the definition
of the flip. No project database or training was involved in the reads.

| Panel | CLI JSON bytes for raw rankings | CLI JSON bytes for means |
| --- | ---: | ---: |
| W19 | 1,164,906 | 712,393 |
| W48 | 777,662 | 475,363 |

These are sums of stdout bytes including formatting and evidence IDs.
The smaller reports answer the family question and lose the individual
future scores. They cannot replace the raw view for diagnosing a turn.
The result does not establish an advantage in researcher time.

The saved-case, saved-product and comparison suites initially passed
51 tests. A new duplicate-option test then caught an uncaught CLI
exception. At 8f7e6e6d a repeated selection returns exit 2 with guidance.
All 73 saved case, product, condition, comparison, export and shared
batch tests passed with a disposable PostgreSQL 16 database. A second
offline pass at that revision produced byte-identical CLI output for
all 40 requests and again matched the Python API and forecast arrays.

The private saved-case-means-2026-12-29 collection has the replay
driver, outputs and exact revisions. From this repository with
PYTHONPATH set to its root, clone study/project.bundle from each of
jepa-replication-2026-12-28 and jepa-crossed-seeds-2026-12-29 into
separate fresh folders. Run the driver with the W19 clone, W19
study/outputs, W48 clone, W48 study/outputs and a new empty results
folder, in that order. The check uses CPU NumPy and no project store.
