# F29 · Why did eight controllers account for most of the priority gain?

## Retrospective protocol fixed before crossing the assignments

[Steering priority](https://github.com/MrScripty/Tuldok/pull/745)
reported that eight controllers assigned the reverse rule supplied
94% of the saving from ranking requests by closeness instead of
arrival order on faster trips. That comparison changed the group
and the rule together. Use the already recorded costs for both
rules on each controller. These are the same validation cases.
This can explain the observed difference within this simulator.
It cannot establish generalization or a cause of training differences.

Use equal weight per fit and equal weight per start. Define the gain
as order cost minus close cost. At each speed compare the average
gain per start in the group of eight under reverse (A) with that
in the other sixteen under near (D). Also recover the gain of the
eight under near (B) and of the sixteen under reverse (C).
Report the effect of switching rules in each group and the effect
of changing groups under each rule. Split A−D into

* the average within-group rule change ((A−B)+(C−D))/2,
* the average within-rule group difference ((A−C)+(B−D))/2.

Include their interaction (A−B)−(C−D) separately. Identify a larger
contribution only if it is positive and larger in absolute size
after omitting any one controller or any one of the four start
panels separately and with all data. Report both speeds separately.
At higher speed also contrast the original assignment with every
way to choose eight of these 24 for reverse. Compare **priority
gains**, not absolute policy performance. This is a finite reference
distribution, not a significance test or an independent evaluation.

For each cell count forecast replacements. Split the diagonal gap
into changes in replacement frequency and net saving per replacement
by averaging the two orders of substitution. Leave this split undefined
if either cell has no replacements. Verify the same batch sizes,
match the short/deep counterfactuals and require the contribution of
added minus displaced requests to equal the direct cost contrast.

Use CPU only under 4 GiB with one math thread. Check both independently
recovered exports against their own pinned inventories. Require
unchanged fit IDs and weights, distinct evaluation IDs, identical
numeric results and agreement with Tuldok's paired reader within
1e-12 cost units. Reuse all 24 fits. Commit an analysis child with
a note, preserve the parent links and check for zero rebuilds.
