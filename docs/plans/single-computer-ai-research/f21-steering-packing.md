# F21 · Does four-step steering need a full batch for each forecast?

## Before measuring

[Steering depth](https://github.com/MrScripty/Tuldok/pull/719)
improved on the two-step rule for all 24 countdown fits. That code
made six network calls on an entire panel at every simulated future
step where anyone needed a forecast. Measure the price of the same
decision with fewer network inputs and fewer calls. Keep the decision
rule fixed. No search for a different horizon or a new training recipe.

Use the two independent, pinned depth exports at 56af89e0, all seeds
301 through 324, four panels 718301 through 718304 and 512 original
starts each. Verification includes their reflections. Time original
starts only. A fit contributes equally, regardless of its number of
offers. These are known starts and networks from F20. A replay tests
reproducibility and timing sensitivity, without adding trained fits.

Retain the same ten ordinary decisions and the original two opposite
network readings per decision and clock signal. At the first extra
offer predict both possible outcomes up to the horizon or the end of
the trip. Compare five implementations in one driver.

1. Two-step forecast on all rows.
2. Four-step forecast on all rows.
3. Four-step forecast restricted to newly eligible rows.
4. Two-step forecast on eligible rows with the six network inputs
   concatenated into one batch per predicted step.
5. Four-step forecast with the same restriction and concatenation.

Compare every command, offer, first veto and final cost with the saved
F20 outcomes, both with and without reflected rows. A single mismatch
rejects the optimization. Verify each inventory before and after,
require disjoint producer histories and identical semantic results.
Measure network calls and input rows outside timed regions. Include
indexing, policy, simulation and final reductions in timings. Exclude
setup, file I/O, hooks and verification.

Use CPU torch 2.14.0+cpu, one math thread on core 6 with reduced priority,
4 GiB without swap, CUDA hidden, and a ten-minute limit per export.
Require 10 GiB free before recovery. Warm each method once per panel
and fit. Time five cyclic orders with each method in each slot once.
Reverse each order for replay. Rotate the starting method between
panels. Retain elapsed and thread CPU nanoseconds. For each fit take
the median of 20 paired ratios. Report the median across 24 fits,
number faster and range of medians leaving one fit out.

Prefer packed four over dense four if all checks pass, at least 20 fits
run faster, and median elapsed and thread CPU times each fall by 15%
or more in both exports. Also compare against dense two and packed two.
Call four competitive with two at a given implementation only if its
median elapsed and thread CPU costs are within 10% of two or better
in each export. Report the observed F20 gain at the corresponding
cost. These measurements cover one CPU, network size and panel size.
