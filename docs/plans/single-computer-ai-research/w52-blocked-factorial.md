# W52 · Check interactions within a sampling stream

## Protocol before implementation

In W50, two selected initializations each used the same two sampling
streams. W51 showed why the ordinary factorial analysis must refuse
repeated cells. Calling the four combinations independent seeds would
give misleading uncertainty. The selected metric also includes two
readout methods whose rankings can disagree. Averaging them would
answer a different question.

Extend the existing factorial read to keep the two levels of one
explicit recipe setting separate within each seed. Also allow separate
results by a recorded group field, including without an extra recipe
setting. Keep these estimates descriptive. Return all cells and
conditional effects with their evidence. Never manufacture new seed
IDs, pool streams, construct intervals or select an arm. Retain the
ordinary interface and refusals. Require a complete design, disjoint
fit histories, matched case and group keys, no missing scores and one
remaining design across the entire selection. Bound output groups.
Reject comparisons where two levels of the chosen evaluation field
cover different cases or remaining group keys.

Use the retained W50 bundle at 9aa329a0. Build all 65 runs from a
clean clone with hidden CUDA, two single-threaded workers, 3 GiB
total memory, 30 minutes and 3 GB scratch. Keep the training targets
and scores unchanged. Read sharp and ordinary errors separately by
stream and method through Python and CLI. Require identical JSON,
unchanged run records and no new work on replan. Compare each of the
128 cell means to W50's frozen CSV within 1e-9 percentage points.
Check every reported effect against independent arithmetic. Check
that error reductions computed from the cells recover the recorded
first-update and head decisions. Keep the full evidence. This is a
workflow and reproduction test on known observations.
