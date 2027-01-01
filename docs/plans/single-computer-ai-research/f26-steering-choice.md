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
