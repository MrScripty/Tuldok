# W69 · When does the JEPA teacher mismatch reduce command use?

## Protocol before training

[The final linear probes](../../research/jepa-command-access.md) found
a larger gain from steering information when the initial teacher and
student matched. Trace its development on the same 72 fits, without
selecting models or stopping on test errors. Use the full and center
teachers crossed with the six student and six teacher draws from
[W66](w66-teacher-start.md). Preserve stream 97, EMA rate 0.01 and
687 updates. Freeze the initial state and the states immediately after
updates 8, 32, 64, 128, 256, 512 and 687. Keep the Tuldok training
graph, branch parent, design parents and paired comparisons.

For each state fit new linear probes on 32 ordinary calibration
families only. Reuse W68's 64 test families, giving each future equal
weight. Record the per-future relative density and learned edge
magnitude errors for both widths and all four feature sources.
Keep training and evaluation separate. The test set is already known.
This study is exploratory and cannot provide new independent evidence.

At each step, define command gain as the pooled error minus forecast
error in percentage points. For a student subtract its average gain
over the five other teachers from its matched gain. Average over
students. The primary series is sharp density for the full teacher.
Report the first sampled step from which this gap remains at or above
half the final positive gap, including the final step. Require this
at the same step and later in all six leave-one-seed-out subgrids,
using each subgrid's own final gap and dropping that seed on both
axes. Label it early only at or before 128, when the initial teacher
coefficient 0.99^step is still above one quarter. Report exact sampled
values even if this criterion fails. Do not interpolate onset. Examine
the center teacher and magnitude as secondary checks. A temporal
association cannot identify why the gap appears.

Pilot 307 and 311 at steps 0, 2, 4 and 8. Require zero initial gap,
the original W66 traces, fit reports and final tensors, complete
measurements and independently calculated effects. Require all final
full-study errors to agree with W68 within 1e-8. Verify a fresh Git
bundle replay with disjoint run IDs, identical snapshots and scores,
and zero remaining builds. Use a private PostgreSQL 16 socket, hidden
CUDA, four single-thread recipe or evaluation jobs, 5 GiB combined
with swap disabled. Preserve private projects, evidence and backups.
