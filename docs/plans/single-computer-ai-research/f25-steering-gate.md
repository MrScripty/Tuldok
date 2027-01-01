# F25 · Can a vehicle decide when to look farther on its own?

## Choice before evaluation

Reusing the 24 countdown controllers from Steering depth, compare
a rule based on the sign of a single vehicle's two-step advantage
with one based on closeness. Neither can see the number or order
of other vehicles. The earlier Steering cohort study showed that
batch size can affect individual commands even with a high mean gain.

[Calibration](../../../examples/model-families/gate/calibrate.py)
used only the four prior validation panels 720301–4. At a first
opportunity to coast, the immediate cost favors coasting by construction.
When the second command reverses this recommendation or ties, extending
the prediction to four commands captured 55.48% of the total gain
for 20.39% of the additional network rows. The reverse direction
used the other 79.61% for 44.52%. This is exploratory on reused fits.
Freeze a comparison against an absolute gap of 0.00075, halfway
between 0.0005 and 0.001 (14.66% and 27.85% of rows on calibration).
Do not tune it to the new panels.

## Decision

Use validation panels 720401 through 720404 of 512 new starts and
the same ten commands. Compare short (two), deep (up to four),
reverse (extend when predicted saving is nonpositive), and near
(extend when absolute saving is at most 0.00075). Use all available
commands on the last ticks up to each horizon. No test data.
Repeat reverse and near in four consecutive batches of 128 and
four interleaved batches of 128. Check the reflected states too.

1. Require identical commands, choices and costs across all three
   layouts for both selective rules and exact reflection symmetry.
   Independently reconstruct both possible paths, the selections,
   actions, readings and work. Inspect a disagreement between rules.
2. For full batches, compare mean cost saved from short, weighting
   every fit equally over the same starts. Report shares of the deep
   saving and extra network rows. Require a positive deep saving,
   reverse retaining at least 50% with each fit omitted in turn and
   overall, and at most 25% of extra rows overall. Report calls too.
   Counting inputs cannot establish a speed advantage.
3. Compare reverse with near by net saving per extra row on the
   pooled panels and omitting each fit in turn. Require strictly
   higher efficiency throughout for a preference. Report the counts
   helped and harmed and the contributions to gain from shared and
   exclusive selections. Unequal budgets preclude an equal-work claim.
   These are descriptive tests on new starts with fixed fits.

Recover Steering cohort at b9cc2e3e into two isolated databases.
Require 24 existing fits, 24 new CPU evaluations per copy, no GPU,
no training, four logical CPUs, one math thread, at most two jobs
per build, 4 GiB RAM without swap and at least 10 GiB free at start.
Keep the two exports, original fit identities and hashes, distinct
evaluation IDs, exact replay results, backup and Map ancestry.
