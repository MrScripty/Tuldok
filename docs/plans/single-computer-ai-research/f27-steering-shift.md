# F27 · Do personalized steering rules survive a change in speed and budget?

## Frozen before new evaluations

[Steering choice](https://github.com/MrScripty/Tuldok/pull/739) selected
reverse for eight controllers and near for sixteen using validation
starts 720401–4. The choice predicted 22 of 24 winners on panels
720501–4, but used more network inputs than either fixed rule. Test
both concerns without changing the saved choices, thresholds, fits,
dynamics or cost. Do not use reserved evaluation data.

Use four fresh validation panels 720601–4 of 512 starts each. After
the standard ten warm-up commands, either keep the state or multiply
only its velocity by 1.5. Pair by panel and start. Refuse duplicate
base states or overlaps with the two prior sets. Compare the same
24 countdown controllers on 10-command trips. Check reflection as
a symmetry test and count each start once per speed. Keep the two
speed results separate.

Use both the original extension rules and a matched intervention.
At each step, keep all requests shared by reverse and near. Give
each rule the smaller of their two exclusive request counts. Keep
the first qualifying requests in the panel's random generation
order. Require identical network batch sizes in order across both
matched alternatives and their frozen choice. No padding. This is
a batch-dependent policy. It matches calls and inputs, without
matching wall time or assuming that the cap preserves each rule.

## Decision

The primary test is faster starts with equal network work. Report
the other three cells as controls. For each cell require the chosen
mean trip cost to beat **both** alternatives, overall, after dropping
any one controller and after dropping any one whole panel separately.
Require at least 18 strict winners predicted out of 24. Report ties
separately. A claim that both changes preserve the result requires
all four cells to pass. Report retention of the deep improvement
over short and the fraction of additional input rows without using
either to select a rule.

Distinguish a speed effect from the allocation effect by crossing
both. To check sensitivity to the ordering of exclusive requests,
compute the exact expectation over uniform thinning separately
at each step using both saved trajectories. Each eligible vehicle
gets just one opportunity. Its trip cost after either decision does
not depend on the other allocations. Require agreement of the
primary pass or fail decision with this expectation for robustness
to ordering. Enumerate which controllers change their preferred
rule. Separate paper gains from practical decisions by reporting
the costs of incorrect choices.

## Independent checks

Recover the same trusted parent backup twice. Use one Git revision
for both workspaces with CUDA hidden, CPU-only PyTorch, one math
thread per job and at most two concurrent evaluation jobs. Require
only the 24 new evaluations on each build, then zero pending builds.
Verify evaluator links and model bytes, independently reconstruct
commands, allocations, costs and work, and compare the two copies
and Tuldok's pinned within-arm reports at each speed. Retain both
sets of scores and link the new study to its parent and original
models in the Map.

## Results on 1 January 2027

**The primary test failed.** [Steering shift](../../../examples/model-families/shift/README.md)
explains the result. The frozen choice passed both unrestricted
cells but failed both matched cells. At higher speed it correctly
predicted 17 of 24 winners with matched work and lost 1.93 millionths
per trip relative to near. In expectation over uniform thinning it
predicted 18 but still lost 1.61 millionths. Each matched alternative
made 5,201 network calls with 2,229,558 inputs at higher speed and
5,055 calls with 2,193,342 inputs at original speed. The independent
checker also matched the batch sizes in execution order.

Changing only speed switched the unrestricted winner for controller
316. With equal work it switched strict winners for 311, 317 and 322.
Controller 305 went from a tie to a strict preference. At original
speed, matching work switched strict winners for 303, 310, 312 and
322. At higher speed the corresponding list was 303, 310, 311, 312,
316 and 317. Under matched work, choosing the wrong rule for some
controllers cost 5.74 and 7.29 millionths per trip on average at
original and higher speed respectively, compared with always knowing
the better rule for each controller. This comparison uses hindsight.

The [data](f27-results.json) give per-fit near minus reverse gaps,
mean costs saved relative to short, speed-specific work and decisions.
Panel omissions follow the four panel numbers in order. The
[removed forecast analysis](../../../examples/model-families/shift/removed.py)
was exploratory after seeing the first evaluation. It accounted for
both gaps to fixed rules by comparing commands and summing the
cost of every affected trip. The same analysis matched on replay.

## Evidence

Protocol 82cc626e preceded evaluator 1ac4647e. Tuldok used main at
16fb3f29 and study revision be278ef5, a direct child of f910d1da.
Both plans reused all 24 fits from 56af89e0. After the evaluations
both showed zero pending builds. Both copies verified 786,432
scores each, all 48 distinct evaluation runs and the original model
file digests. The 6,144 base states across the three studies were
distinct. The paired reader agreed with all 384 seed effects on
each copy within 1e-12. No GPU work ran.

All 88 steering tests passed. The retained library contains both
score exports, frozen choices, analysis and the verified 1,064-product
backup. The staged Map had 351 studies. Browser checks at 1440 and
390 pixels followed all 24 evaluations to the original fits and
back to the parent and child evaluations. The private archive
`steering-shift-2027-01-01` includes plans, reports, checks and
screenshots.

A useful next intervention would keep each controller's total network
rows fixed while varying which step gets them. It could separate
a shortage of forecasts from the timing of their allocation.
