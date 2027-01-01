# F17 · Can the controller recognize a missed chance to coast?

## Decision before scoring

[Steering scale](https://github.com/MrScripty/Tuldok/pull/703)
found that newly triggered vetoes saved cost in aggregate. Knowing
which original paths never veto would require future information.
Test a rule that can act without that knowledge. Restore both copies
of study 50ff5ee3, keep all 32 paired fits, and use 512 new starting
conditions with reflections (717200). No tuning on this panel.

Start with the zero-clock proposal and the original late gate at
−10/19. Keep the first veto of a nonzero thrust. Allow one extra
reason to veto before it. Once a veto fires, return to ordinary
zero-clock feedback on the next step. Never veto twice.

| Rule | Extra reason |
| --- | --- |
| intact | None |
| near | Either x − 0.01 or x + 0.01 makes the late gate coast |
| cheap | Coasting costs strictly less at the next transition |
| both | Both near and cheap |
| last | Cheap on step ten only |

The 0.01 displacement is fixed across decisions. Only the gate
sees it. The cheap test uses known dynamics and next-step cost
including thrust, without looking up later actions or costs. The
last rule can exploit the known horizon. Use each rule in closed
loop and score original zero-clock cost minus actual ten-step cost.
Positive is better. Include paths without a veto in all averages.

## Matched random control

For each fit match the number M of paths on which both acts before
intact (including a previously absent veto). Let n count the nonzero
commands strictly before the intact veto, or all nonzero commands if
it never fires. Use the same probability p at each opportunity until
a veto fires. Solve sum(1 − (1 − p)^n) = M over the 512 starts.
Use p = 0 for M = 0 and p = 1 at full coverage. Integrate exactly
over the first successful draw, using intact when all draws fail.
Match the expected count to 1e-9. This retrospective control uses
the aggregate intervention count and does not match the step or
vehicle. Only the five deterministic rules are online policies.

## Decision and checks

On countdown fits compare both with intact and with the matched
random rule. Require positive mean improvement, more positive than
negative training seeds and a positive mean after dropping any
one seed for each comparison. To attribute a gain to newly reached
starts also require a positive mean contribution from starts with
no original veto. Report that contribution separately from earlier
vetoes on already reached starts. Keep 512 as the denominator.
Count beneficial, harmful and tied interventions. Report the
single-condition and last-step controls, constant-trained fits and
seed sensitivity descriptively. No population or optimality claim.

Use CPU only, two evaluation workers, one math thread each, 4 GiB
and no swap. Require 64 reused fits, 64 new evaluations and no
training per independent restore. Verify the exact states, actions
and times from saved weights, physical savings within 1e-5, random
expectations and scores within 1e-12 from the stored cost table.
Compare Tuldok's paired changes with direct reductions. Require
identical numeric reports with distinct producers, two verified
backups and the research Map parent and all 64 score-to-fit links.

## Exploratory analysis after the first report

The cheap-only extension saved more on average than both. Check why.
Compare cheap to intact, both and last by seed. Partition the change
against intact by the first extra skip (steps 1–9 or step 10).
For changed paths split the total cost difference into the immediate
saving at the first disagreement and the later change after feedback.
Reconstruct all costs independently from commands. Require agreement
with recorded total differences within 1e-5 per start, an immediate
benefit on every change and no later change on step 10. Check the
gap against both separately on paths where the proximity requirement
blocked an extra veto altogether or only delayed it. Use the same
full denominators. Report seed variation including whether a few
fits dominate the mean. This analysis cannot select a policy and
then establish its superiority on the same observations.

## Findings on 1 January 2027

**The combined rule passed the primary criteria on the countdown
controllers.** The [worked examples](../../../examples/model-families/online/README.md)
show both a successful extra skip and a costly one. In the
[results](f17-results.json), primary includes all prespecified
comparisons and exploratory covers the subsequent cost breakdown.
All by_seed arrays follow seed order 201 through 232. Contributions
average over all 512 starts per fit. Positive numbers mean lower cost.

| Countdown comparison | Mean gain | Better / worse / tied seeds | Range dropping one seed |
| --- | ---: | ---: | ---: |
| Both minus intact | +0.00008566 | 17 / 3 / 12 | +0.00006480 to +0.00009187 |
| Both minus matched random | +0.00043799 | 20 / 0 / 12 | +0.00040992 to +0.00045212 |
| Both minus near | +0.00006611 | 22 / 0 / 10 | +0.00004734 to +0.00006825 |
| Both minus cheap | −0.00073807 | 12 / 20 / 0 | −0.00076917 to −0.00062179 |
| Both minus last | −0.00028802 | 13 / 15 / 4 | −0.00030765 to −0.00024038 |

New coverage contributed +0.00005845. Of those 908 additional skips,
498 helped and 410 hurt. Moving an existing veto earlier contributed
+0.00002721 across 845 starts. These decisions share training seeds.
The constant-clock control also improved over its intact rule
(+0.00017923, 11 positive, five negative, 16 ties).

### Why did the simpler control do better?

The cheap-only extension had the largest mean saving on both sets of
fits. Its countdown gain over intact ranged from −0.000217 on seed
224 to +0.004343 on seed 206. The mean was +0.000824 and the median
+0.000169. Dropping any one seed left the mean positive, but the
difference in magnitudes matters. Ten seeds lost ground.

Only 49 of its 6,539 extra or earlier skips were on step ten.
Those contributed +0.00000259 to the mean. The other 6,490 contributed
+0.00082114. The extension still saved +0.00045005 over the rule
restricted to the final step. Later feedback reduced immediate savings
on 29 seeds and increased them on three. This decomposition uses
the same fits that suggested the analysis. No new confirmation panel
was used. The random rate was matched to the combined rule only.

## Verification and retention

Protocol eee38d58 preceded evaluator 5a9e6746. The exploratory check
was specified at 990aa688 after reading the first report. Tuldok
2e3a3654 recovered the two projects independently with PostgreSQL 16,
Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5 and SafeTensors 0.8.0.
Both produced study 7d9d9d05, reused 64 fits, ran 64 evaluations,
returned zero builds on replanning and verified 832-product backups.
Each independent check replayed 10,485,760 physical commands across
the unmodified, forced and online rollouts and checked all 196,608
scores. Array hashes, decisions and reports agreed across 384 distinct
producer IDs. The exploratory cost reports matched exactly. On each
128-product selection the separate by-arm CLI at 536ba7b5 matched
all counts and all 350 numerical comparisons to within 1e-12.

The private archive is steering-online-2027-01-01. In the desktop
library open **Reinforcement learning / Steering online**. The
model-families branch study/steering-online follows study/steering-scale.
The 341-study Map linked the parent and each score to its original
fit, revision and recipe at 390 and 1440 pixels. Reload and logout
passed. This check used a private loopback workspace, isolated profile,
headless Chromium with GPU and sandbox disabled, no display session,
a 32 GiB shared memory mount and a 230-second timeout. It measures
automated navigation. Human usability remains open.

All 98 steering and saved comparison tests passed. A fresh clone of
the retained bundle, the retained backup verification and a replay
of both analysis scripts reproduced the original reports. Refreshing
a copy of the installed library preserved the index and offline page
byte for byte. The index is now 7,922,155 bytes. The installed writer
still lacks the [compact fallback](a68-map-capacity.md) on main.
