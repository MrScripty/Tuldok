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

## Outcome on 1 January 2027

**Prefer the packed implementation for four steps.** It met the
improvement rule on both exports and failed the 10% comparison with
two steps. The [study guide](../../../examples/model-families/packing/)
explains how to reproduce the work and choose a policy.

The table reports the median of 24 fit ratios. Lower is faster.
Ranges omit each fit once and recompute the elapsed median. The
[raw reports](f21-times.json) also retain thread CPU measurements,
order, network work, action and cost digests and producer identities.

| Method / reference | Elapsed | Omit one fit | Thread CPU | Reverse elapsed | Reverse omit one | Reverse thread CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dense four / dense two | 1.691 | 1.688–1.693 | 1.691 | 1.675 | 1.672–1.678 | 1.675 |
| Selected four / dense four | 0.776 | 0.762–0.790 | 0.776 | 0.776 | 0.768–0.784 | 0.776 |
| Packed four / selected four | 0.906 | 0.904–0.908 | 0.906 | 0.910 | 0.909–0.911 | 0.909 |
| Packed four / dense four | 0.710 | 0.694–0.727 | 0.710 | 0.707 | 0.703–0.711 | 0.711 |
| Packed four / dense two | 1.168 | 1.168–1.169 | 1.168 | 1.172 | 1.171–1.173 | 1.171 |
| Packed four / packed two | 1.406 | 1.406–1.407 | 1.406 | 1.417 | 1.415–1.418 | 1.416 |
| Packed two / dense two | 0.852 | 0.851–0.853 | 0.852 | 0.858 | 0.858–0.858 | 0.858 |

Every fit favored the faster side of each contrast on both clocks and
exports. Rounding can hide small differences between omission bounds.
Selecting eligible rows eliminated 4,123,992 network inputs without
changing the call count. Packing those queries then removed 7,570
calls at identical row count. This isolates two sources of cost. It
does not explain all remaining time, which includes simulation,
indexing and sequential policy dependencies. Four-step feedback
retained the same mean benefit of 219.45 millionths per start over
two steps on these 49,152 original fit and start combinations.

### Evidence and retention

Protocol fe40fd9b preceded the [driver](../../../examples/model-families/packing/measure.py)
and [policy](../../../examples/model-families/packing/policy.py)
at 51ebf169. Both measurements verified the complete pinned evaluation
and training inputs before and after. All five methods matched F20
on all panels with and without reflected rows. Each export ran 2,400
timed rollouts. The two reports agreed on outcomes and work across
96 distinct producers. All 74 steering tests passed.

The recovered project at 9e5aa888 is a direct child of 56af89e0.
Both plans showed 25 built and zero requested builds. The new backup
verified 944 products. The local library retains both input exports,
the project bundle, backup, timing data and analysis under Steering
packing. The Map preserved all 344 earlier entries. The child links
to Steering depth, which owns the 24 evaluations and their fit links.
A refresh on a copy with the installed software preserved both Map
files byte for byte.

The first browser check used the recovered database with a different
checkout and correctly refused the binding. With a separate test
database, loopback Chromium with the GPU and browser sandbox disabled
checked both directions of the family link and each evaluation,
fit and recipe at widths 390 and 1440, plus reload and sign-out.
No independent human session ran. The private evidence directory is
steering-packing-2027-01-01 under Tuldok Research.
