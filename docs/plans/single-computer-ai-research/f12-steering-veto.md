# F12 · Does the late decision transfer to another steering policy?

## Protocol before evaluation

The [swap experiment](https://github.com/MrScripty/Tuldok/pull/677)
changed the history and the decision to skip together. Test the
decision on the same opportunities. Reuse the completed swap study
at `2b35b2ba`, including both independent copies of its 32 pairs of
fits and 512 mirrored starts (717195). This explains a previously
seen contrast. No new generalization or significance test.

Cross three roles, each constant (C) or countdown (K).

1. **History** supplies a saved ten-step path and its proposed commands
   with a zero clock. Replay the original proposals up to the decision.
2. **Veto** asks a network on each pre-action state whether to coast
   with the reading fixed at −10/19. At its first yes on a nonzero
   proposal, branch into delivery and omission of that thrust. Use
   the history's thrust even when the veto network would have chosen a
   different action at zero. Include never-triggered starts in both arms.
3. **Response** controls both branches from the next step with a zero
   clock. Use the original cost. Average the reflected pair as one case.

At each history and response, subtract the saving with C veto from
the saving with K veto. Saving is delivered cost minus omitted cost.
Only call the advantage transferable across these histories if the
mean difference is positive in all four comparisons. Report counts of
earlier, later, unique and shared omissions to distinguish new coverage
from retiming. Decompose each contrast by these disjoint cases using
the full denominator. Describe variation across seeds, including ties.

For each responder split the original source difference into changes
in history and veto, averaging both orders of replacement. Average
over responders and retain the original response term. Require these
three contributions to sum to the original diagonal gap within 1e-12
per seed. Report all 32 seed pairs and leave-one-pair-out mean ranges.
These are descriptive attributions. A veto can change when the
responder takes over. Crossing networks may elicit unfamiliar behavior.

## Verification

Use isolated CPU restores, two evaluation workers, one math thread,
4 GiB and no swap. Require 64 evaluations per copy, all original fits
reused. Reconstruct triggers and every command independently from
parent fits and states. Check float costs within 1e-5, exact agreement
with the parent on shared conditions and identical results across
distinct producers. Verify backups, branch ancestry and run links.

## Findings on 1 January 2027

The [worked example](../../../examples/model-families/veto/README.md)
gives the four comparisons. All were positive. For the countdown
history with the constant responder the leave-one-pair-out range
was −0.00002852 to +0.00029576. The other three ranges excluded
zero. These are sensitivity checks, not confidence intervals.

| Contribution to extra cost saved | Mean | Positive / negative / tied seed pairs |
| --- | ---: | ---: |
| History | +0.000780266 | 16 / 12 / 4 |
| Late veto | +0.000726623 | 16 / 12 / 4 |
| Subsequent response | −0.000178373 | 13 / 11 / 8 |
| Original difference | +0.001328516 | 22 / 2 / 8 |

The [full results](f12-results.json) use lowercase c and k for
constant and countdown in history, veto, response order. A contrast
key gives history and response, varying veto. Each group contribution
uses all 16,384 seed and start combinations as its denominator.
Seed arrays run from 201 through 232. Earlier and later refer to K
relative to C. The two largest positive contributions came from
history and veto. Neither alone reproduced the full mean difference.

## Evidence

The two isolated PostgreSQL restores on Tuldok `75b5fcd4` reached
the same study revision `f04c21d4`. Each ran 64 evaluations, reused
all fits, ended with no pending work and verified a 512-product backup.
The verifier reconstructed 5,242,880 commands and 262,144 scores per
copy. All parent conditions matched exactly. Both copies had identical
weight, trajectory and score digests and identical summaries across
384 distinct fit, swap and veto IDs. All 60 targeted tests passed.

One request for eight metrics exceeded the 200,000-reading cap.
Two four-metric reads retained all pairs, checked a common inventory,
definition, producers and fits, and agreed with independent arithmetic
to 1e-12 on all 128 differences between responders.

The local archive is `steering-veto-2027-01-01`. The research library
retains **Reinforcement learning / Steering veto** and the project
branch `study/steering-veto` under `study/steering-swap`. On the
336-study Map, all 64 scores led to the original fit, recipe and
revision at both 390 and 1,440 pixels. The veto decisions themselves
are committed input data derived from both policies. Use the verifier
and full history to audit them beyond the responder link on the Map.
