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
