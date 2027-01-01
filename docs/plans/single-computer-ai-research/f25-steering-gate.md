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

## Observations on 1 January 2027

[Steering gate](../../../examples/model-families/gate/README.md)
passed both criteria. See the [per-fit results and omissions](f25-results.json).
Reverse kept 54.22% of the deep gain with 19.10% of the extra rows.
Every selective command, allocation and cost matched across layouts.
Reverse saved 14.49% more per additional input row than near but
used 12 more calls. Timing remains open.

The mean and the individual results pointed in different directions.
Eight controllers preferred reverse and 16 preferred near. Six of
276 pair omissions changed the sign of the mean in a separate
[exploratory check](../../../examples/model-families/gate/sensitivity.py).
The two largest gains together determined its sign. Of the 2,048
starts, 484 cost more on average with reverse than near. In all,
610 cost more on at least one fit. Retain this case for comparison
testing, including how researchers discover influential fits.

The protocol at 47c7d579 preceded the evaluator at 92afe3ae.
Both projects used revision e1b4f77d and Tuldok at 0afbfbc5.
Each plan reused 24 fits from 56af89e0 and required just the 24
evaluations. Both subsequent plans showed 25 built items and zero
requested builds. Independent replay verified 393,216 validation
readings per export, original fit IDs and weights and 48 distinct
evaluation runs. All 80 steering tests passed. A separate checkout
of the within-arm reader at 0bf00e1b agreed on all eight contrasts
and 192 fit differences per copy. Reading the two sets of four
contrasts separately gave identical paired changes.

The private archive steering-gate-2027-01-01 under Tuldok Research
includes the plans, two inventories, pinned reports and browser
checks. The local library retains both score exports, project bundle
and verified 1,016-product backup. Verifying from this library copy
reproduced both reports and their summary byte for byte. The Map
has 349 studies. The only changes to previous entries were references
to the reused training runs on Steering depth. Loopback Chromium,
with GPU and browser sandbox disabled in an isolated network, checked
both directions of the Steering cohort link, evaluation to fit and
recipe for all 24 runs, reload and sign-out at 390 and 1440 pixels.
This was an automated check.
