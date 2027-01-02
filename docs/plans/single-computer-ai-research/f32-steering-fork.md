# F32 · Can a steering controller afford to simulate both complete paths?

## Decision before scoring

[Steering routing](f31-steering-routing.md) found no alternating schedule
meeting its timing rule. Leave that decision in place. Test a different
execution strategy on fresh simulated starts. At the first extra offer
to coast, exactly two continuations remain. Predict both together using
the known dynamics, starting state and frozen policy alone. Compare
their remaining costs and send the lower-cost sequence. Never read
future observations. This only applies to the deterministic simulator
and the single optional offer in this family of policies.

Branch from Steering routing at 3322fbb0. Recover the trusted backup
twice. Keep all 24 countdown policies (401–424) with their original
weights. Use validation panels 721001–4 with 512 starts each, generated
as in Steering demand with initial velocity multiplied by 1.5. Include
the negative of each state as a check only. No tuning or training.
Leave at least 10 GiB free. Use CPU PyTorch, one math thread per job,
two evaluation jobs at most, four logical CPUs, 4 GiB without swap,
CUDA hidden and five minutes per evaluation.

Compare the existing two and four command forecasts with the complete
ten-command simulation. The offer rule and late veto stay fixed. On
ties keep thrust. Reconstruct the two and four command decisions from
the two paths and check against the original simulator, including all
commands, offers and costs. Independently execute the alternatives
with separate policy calls. Require reflection, identical replay and
distinct evaluation producers, and verify reuse of the original fits
and zero builds on replan. Keep the study, backup, scores and parent
on the native Map.

Use average cost per trip within each controller, then equal weight
across controllers. Report gains, ties, losses and omissions by fit
and panel. Count changes and reversals at the offer. Report the
worst individual loss against four commands even if none occur.
For a useful improvement require lower mean cost than four commands
on every panel and after each single-fit omission, with no increase
in mean cost on any controller. Retain unexpected floating point
differences. Treat all comparisons as descriptive. The independent
units for trained policy variation are the 24 fits. The second copy,
shared starts and reflections do not add independent fits.

## Work and time

Compare the three methods on the same batches. Count actual network
calls and input rows outside the timing loop. Include action selection,
state simulation and returned actions and costs. Exclude network loading,
file verification, mirrors and writing outputs. Warm each method once
per batch then run all six permutations once per controller and panel.
Reverse controllers, panels and permutation order for the second copy.
Use core 6 with the same memory and CPU thread limits. Keep interruptions.
Sum per-controller, per-panel medians separately for elapsed and calling
thread time. Require at least 10% less time than both baselines on both
clocks in both orders to recommend the implementation for this simulator.
Report network work separately. A speed change cannot by itself establish
which operation caused it or how this behaves on a GPU or a physical device.

## Follow-up after observing the timing result

Complete forecasts met both original criteria. They made 960 calls and
processed 2,949,120 rows. The shorter policies made over four times
as many calls while processing fewer rows. Test how much the comparison
changes when the two shorter policies also batch their ordinary proposal
and late veto queries, including both reflections. Keep the original
conditional lookahead code and its network shapes. Require identical
actions, offers and costs and exactly 30 fewer calls per batch at the
same row count for each shorter policy. Repeat the same three-way timing
protocol and threshold. Keep the first result regardless of this outcome.
Any residual difference includes both conditional scheduling and the
different amount of forecasting. Do not attribute it all to call count.
