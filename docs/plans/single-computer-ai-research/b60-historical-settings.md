# B60 · What does keeping settings in their own files cost?

## Decision before measurement

At d96dfbd2, comparing a saved seed panel reads the recipe definitions
in groups, then launches a separate Git lookup and read for each
settings file. The benchmark and recipes also locate the same checkout
twice. Measure the effect on a complete diagnosis. Keep exact commit,
project ID, regular file, individual size, combined byte and execution
checks. Detect checkout edits by reading only the historical version.
Do not save a process-wide cache.

Clone the three [B36](b36-repeated-losses.md) validation pilots.
Move each selected recipe's settings to its own JSON file relative
to the code root. Commit, build the studies on CPU at seeds 17 and 29
and export with lineage. Compare every measurement with the original
inline study. Verify all archived products and require an empty repeat
build. No new model selection. Treat the two layouts as replays of
the same experiment.

Measure compare_saved_seeds with limit 200 on NLL, energy and
endpoint using each layout. Require the same complete report before
and after the change on each export. Include one warmup and 24 timed
calls in one interpreter per reader, pin to one CPU with CUDA hidden,
alternate reader order and repeat in reverse study order. Record
Git calls separately. Target at least 20% lower median on each
external panel with no inline regression above 10% in either series.
Compare against direct Python given prepared trusted settings and
verified file capture. Require 10% less time than the faster applicable
control for a competitive gain. Report that comparison separately.

Also read the 72 recipes of the JEPA starting teacher grid twice,
once as committed and once with only the settings externalized in
a private child commit. Compare every normalized run, the number of
Git calls and reader times. This is a recipe lookup test only.
Never relabel the JEPA scores or attribute a fit to this child commit.
Require fewer than 12 Git calls and at least a 3x speedup on the
external grid. Check missing, linked, invalid and repeated paths,
changes after checkout, exact budget and over-budget refusals.

## Intermediate result and follow-up

At c2644ba3, external median times fell by 34–39% across both series
and JEPA external lookup fell from 149 Git calls to nine. Inline plume
time rose from 20.47 to 22.72 ms in the first series (11.0%) and
from 20.70 to 21.34 in the repeat (3.1%). The first series missed the
10% ceiling. Both readers still located the same project twice.

Keep the original criteria and repeat both series against d96dfbd2
after reusing the exact project location from the verified benchmark.
Require a single repository discovery for each single-commit panel.
Retain both sets of timings. Rehearsals on other cores may affect
wall times. One decoder qualification is running on a separate core.
