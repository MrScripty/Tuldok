# B28 · Find repeat failures behind an average

## Decision and checks

In a plume trajectory either future can regress while the other
improves. At 0fe92b7b the cases command compares individual subjects.
Matrix summaries count unanimous case regressions after averaging
readings. They do not identify every repeatedly worse reading on
ordinary paired studies. Use the current seed selector and verified
results to expose this diagnostic through cases and the Python API.

Require at least two complete, independent fit pairs. Report exact
case and group keys that get strictly worse on every matched seed.
Observe declared directions. Rank by adverse mean change, then by
case and group. Mark a recurring loss hidden when the case mean
across readings and seeds ties or improves. Include seed values,
evaluation run IDs and fit IDs. Reject missing, ambiguous, shared
or stale evidence. Preserve existing single-subject behavior.
Use no new data or model selection. These are observed counts.
Do not infer population significance.

Rebuild the three B10 quick validation projects from their retained
Git bundles, plus the W26 JEPA benchmark from 94ef520 using the same
four conditions. Use one CPU trainer thread per fit with CUDA hidden
and isolated storage. Check all primary scores against prior exports.
Independently calculate the complete answers without Tuldok analysis
code. Check every ranked key, direction, magnitude, seed and producer.
Require 1e-9 agreement on scores and no new runs from queries.
Exercise both directions and negative cases on fixtures.

Compare the three B10 projects with a prepared direct Python index
and local MLflow using B10's matched readers. Time registration apart
from diagnosis. Run three rotations of the three clients per project.
In each fresh process include startup through the first answer and
six further queries. Take the median warm time per process. Require
at least 10% less median time than the fastest alternative for a
timing win. Record failures. A query must verify both outcomes of
each paired fit and return all repeated losses and producer IDs.
Measure automation only. Keep human task time open.

Scope the implementation to the existing cases path, CLI, v1,
tests and contract. Record evidence here. Keep temporary tracking
records local. No changes to the training workflows or database schema.

## Findings on December 28, 2026

The [cases command](../../contracts/script-v1.md#find-readings-that-regress-across-seeds)
at aad35da9 passed 99 focused tests. All 216 primary validation scores
and 32,768 JEPA measurements matched the retained exports exactly.
A separate calculation joined raw scores to recorded inputs, checked
all 27 comparisons including later pages and recovered the complete
ordering, changes and producing runs. Before and after run inventories
were identical across all 92 runs.

At seeds 17 and 29, the local decoder regressed on 2 of 32 spans
against full attention. Gating regressed on 6 of 10 character classes
against addition. Scatter regressed on 0 of 12 plume cases across
both seeds against gather. These quick validation projects test
diagnosis. They do not select a model.

On the [four-objective study](https://github.com/MrScripty/Tuldok/pull/414),
compare density-only training against JEPA over eight seeds, for example

```sh
tu cases project test --pair-seeds latent- direct- --metric sharp_center --limit 3
```

| Readout | Ordinary losses out of 128 | Sharp losses out of 128 |
| --- | ---: | ---: |
| Local signed components | 126 | 113 |
| Direct magnitude | 46 | 15 |
| Aligned differences | 0 | 0 |
| Density itself | 0 | 0 |

The largest recurring sharp local loss was scene 17000032, continue,
+36.15 percentage points. Each panel has two futures for each of
64 scenes. No recurring loss was hidden by an improved or tied case
mean in these 27 comparisons. A deliberate two-future test covers that
situation. Zero recurring losses still allows individual losses.

## Time to a checked answer

Times in milliseconds. Three process starts per cell, reporting the
median startup through first answer and the median of three medians
of six further calls. All 189 answers agreed with the raw results.
The [observations](b28-timing.json) include setup and every trial.

| Project | Python first | MLflow first | Tuldok first | Python warm | MLflow warm | Tuldok warm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 78 | 4006 | 544 | 0.34 | 50.4 | 26.7 |
| Character | 79 | 4009 | 706 | 0.39 | 52.5 | 100.6 |
| Plume | 79 | 4405 | 693 | 0.43 | 60.9 | 37.5 |

**No timing win against prepared Python.** Tuldok beat local MLflow
on first access and two warm queries out of three projects. Each
Tuldok call opened the project and verified current products and
training evidence. The other readers used prepared producer IDs and
digests, verified four result files and joined the two paired changes.
MLflow retained a client. The Python index referred to existing
files. Repeated calls include filesystem caching on a shared desktop.

The control used Python 3.12.3 and mlflow-skinny 3.19.0 with SQLite.
Registration with the [B10 helpers](../../../scripts/benchmark_local_tracking.py)
included writing the index (0.12–0.21 ms) or creating a database and
registering four artifacts (5.67–9.68 s). It excludes preparing the
records from Tuldok. Tuldok collected its records during the builds.
No development time or human diagnosis time was measured.

The private paired-diagnosis-2026-12-28 directory retains the project
bundles, exports, inventories, independent checks, matched timing
driver and full answers. The next performance question is how much
repeated verification costs when a researcher changes only the metric.
