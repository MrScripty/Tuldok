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
