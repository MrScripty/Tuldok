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
