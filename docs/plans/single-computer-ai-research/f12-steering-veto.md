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
