# F26 · Can we predict which steering rule suits each controller?

## Before opening new starts

[Steering gate](https://github.com/MrScripty/Tuldok/pull/734) found
a lower mean trip cost for reverse although near won on 16 of the 24
fitted controllers. A few large improvements can overcome many small
losses. Are those differences stable across starts? If they are, can
we exploit them without seeing the new trips?

Freeze one choice per controller using only the four earlier validation
panels 720401–4. Choose reverse if it strictly beat near by average
ten-command trip cost, otherwise near. Eight controllers should receive
reverse. Key choices by the exact model file digest. Refuse a changed
fit. Keep the fitted networks, physics, scoring and prediction rules
fixed. Spend no training or reserved evaluation data. Use the retained
CPU environment and at most two concurrent evaluations, with CUDA hidden.

## Checks and decision

1. Generate validation panels 720501–4, each with 512 fresh starts.
   Refuse exact duplicates within or across the old and new panels.
   Check reflections separately and count each start once. Pair
   all four rules and the frozen choice on the same 24 controllers.
   Recover two workspaces separately. Reuse all original fits, build
   only the new benchmark and check zero rebuilds afterward. Verify
   each saved input graph and replay every action from the weights.
2. For each controller compare the cost of near minus reverse. Report
   the number of correctly predicted strict winners and the mean and
   median paired changes. Repeat with each new panel omitted. Evaluate
   calibration on the same controllers only. An advantage here does
   not establish transfer to new fits.
3. Adopt the choice for this mix only if its mean cost is strictly
   below both fixed rules overall, after omitting each controller and
   after omitting each panel separately, with at least 18 of 24 strict
   winners predicted overall. Require at most 25% of the extra network
   input rows of deep over short overall. Report calls separately.
   Compare with all 735,471 assignments of eight reverse labels. Count
   ties as good as ours. This ranks alternative assignments at fixed
   count, without assuming random allocation or equal compute.
4. Explain differences using the two deterministic trajectories.
   Separate cases where only reverse extended the forecast from cases
   where only near extended. Agreeing allocations must have identical
   costs. Count favorable and harmful changes and total cost saved
   and lost. To distinguish frequency from size, replace each nonzero
   near-minus-reverse difference with its sign and compare the winner
   by count with the winner by cost, pooled and by controller. Also
   decompose the average cost gap into the two exclusive groups at each
   tick of the trip. Report where the aggregate lead comes from. This
   identifies decision consequences, not which training features caused
   the policies to differ.

## Observations on 1 January 2027

[Steering choice](../../../examples/model-families/choice/README.md)
passed the frozen criteria. The protocol at 71e42ff7 preceded the
evaluator at 071a2be8. Both recoveries used the same research
revision f910d1da, a child of e1b4f77d. Tuldok included the merged
within-arm reader at 966d4c6b. Each CPU plan reused all 24 fits
from 56af89e0 and built only 24 evaluations. Both subsequent plans
required zero builds. The calibration and new sets had 4,096
distinct initial states. No new training or GPU use was needed.

Both reports reproduced 245,760 readings each with 48 distinct
evaluation IDs across them. Independent reconstruction checked
the weights, both trajectories, reflections, all rule decisions,
network work and costs. All seven Tuldok paired contrasts agreed
to 1e-12 on each controller. The selected rule correctly predicted
22 winners. It beat near by 20.90 millionths and reverse by 23.01
millionths per trip. The lowest advantage on any single omission
was 15.31 millionths against reverse, dropping panel 720501.
Rows cleared the budget by 0.78 percentage points. These estimates
apply to the same 24 controllers on further validation starts.

[The recorded data](f26-results.json) retain each omission in
ascending order of seed or panel and all eight eligible ticks
starting at zero. Positive gaps favor reverse. The comparison
between earlier and fresh counts and sizes was exploratory after
seeing the reversal. A second enumeration based on swapping labels
found one equal assignment with zero swaps, six at least as good
with one swap and two with two swaps.

The new study exercised the three comparison branches after merging
main into each. At 91919c8a, 193e5ebb and 8064c39b the three main
contrasts with followed cases matched the original seed vectors
on each copy. At 8064c39b all reported extreme omissions matched
enumeration of all 276 pairs per contrast. Dropping 320 and 321
changed reverse's mean advantage to +6.61 millionths. The chosen
policy still led both fixed rules under every pair omission. The
pair check is exploratory. All 86 steering tests passed.

The local research library retains the two score exports and a
verified backup with 1,040 products. The private archive
`steering-choice-2027-01-01` preserves plans, pins, replay reports,
test logs and browser checks. On the staged 350-study Map all
48 runs connected to their original revisions. Browser checks at
1440 and 390 pixels followed the family and each evaluation back
to the fit. The only prior study entry changed was Steering depth
to attach the new evidence for its reused fits.

Next test whether past choices remain useful under a changed start
distribution, and control network rows or elapsed time directly
before concluding there is a compute advantage.
