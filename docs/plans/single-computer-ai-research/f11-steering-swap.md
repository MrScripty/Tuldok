# F11 · Is the benefit in the choice of omission or the response?

## Protocol before crossing policies

[F10](https://github.com/MrScripty/Tuldok/pull/673) found a greater
mean saving from one omitted thrust for countdown training. It also
exposed a difference in how often the two controllers omitted one.
Revisit precisely that panel (717195) and those 32 pairs of trained
policies. This is an explanatory decomposition of an observed result.
Make no new population test or independent replication claim.

Within each seed and each of 512 mirrored pairs of starts, take the
original commands and first omission time from each F10 controller
in turn. Call that controller the source. Keep its original history
through the decision. In one branch deliver the original thrust,
in the other omit it. From the next step to the end of the ten steps,
let the same responder steer both branches with zero on the clock.
Repeat for both responders. This holds the state, proposed thrust,
time left and perturbation fixed across responders. If no omission
occurred, play the original commands throughout both branches.
Include those zero savings. Use the original total cost and average
the two mirrors. Check the diagonal against F10, including actions.

For each seed compute S(source, responder), mean delivered cost
minus mean omitted cost, and average seeds equally. Write K for
clock training and C for constant training. Report all four cells,
both differences between responders at fixed source and both
differences between sources at fixed responder. Attribute the
diagonal gap S(K,K) − S(C,C) symmetrically.

* Source contribution = half the sum of S(K,K) − S(C,K) and
  S(K,C) − S(C,C).
* Response contribution = half the sum of S(K,K) − S(K,C) and
  S(C,K) − S(C,C).

Report the interaction (difference of the response differences),
sign counts by seed, exposure counts and saving per triggered start.
Opposite response contrasts would limit any account based on one
universally better responder. Source combines frequency, timing,
command and visited states. Conditional means do not isolate these.
Swapping policies can place a responder outside its usual states.

## Checks

Use two separately restored projects. Require 64 new CPU evaluations
each, exact reuse of the original fits, no other builds, verified
backups and identical results across distinct run identities. Allow
two concurrent jobs, one math thread each, 4 GiB and no swap. Pin
the F10 scenarios as source in Git and verify their attribution
against the parent export in each copy. Recompute every action from
the source episodes and responder weights, require cost error at
most 1e-5, exact diagonal scores and decomposition error at most
1e-12. Verify the study branch and run ancestry on the Map.

## Result on 1 January 2027

Both responders saved cost on average when the countdown controller
supplied the omissions. Both lost cost on average on the constant
controller's histories. The source changed the direction of the mean
effect even when the response policy stayed fixed. The [worked
example](../../../examples/model-families/swap/README.md) includes
the four cell means and CPU replay instructions.

| Change from constant to countdown | Mean effect on saving | Positive | Negative | Tied |
| --- | ---: | ---: | ---: | ---: |
| Both roles, original gap | +0.001328516 | 22 | 2 | 8 |
| Source with constant responder | +0.001703738 | 21 | 3 | 8 |
| Source with countdown responder | +0.001310041 | 22 | 2 | 8 |
| Responder with constant source | +0.000018476 | 8 | 5 | 19 |
| Responder with countdown source | −0.000375222 | 10 | 11 | 11 |
| Average source contribution | +0.001506889 | 21 | 3 | 8 |
| Average response contribution | −0.000178373 | 13 | 11 | 8 |
| Interaction | −0.000393697 | 10 | 14 | 8 |

The two contributions sum to the original gap. As a sensitivity
check added after observing the means, dropping each seed pair in
turn left the source contribution between +0.001401 and +0.001596.
The response term stayed negative but was positive on more seeds
than it was negative. The small difference on constant histories
changed sign when dropping some seeds. These ranges describe
sensitivity to individual seeds. They provide no confidence level.

The [measurements](f11-results.json) list seeds 201 through 232 in
order. Cell keys name the source first and responder second. The
conditional saving divides total saving by affected starts pooled
across seeds. Each exposure count treats a reflected pair as one
start. The evidence supports an effect of choosing different
omissions and histories. Testing which states make an omission
valuable would require controlling timing, direction and motion.

## Reproduction and limits

Committed the protocol at 29a05a61 and evaluator at a2b15166.
Study revision 2b35b2ba on branch study/steering-swap descends from
b6bafba4. Search the Map for **Which controller benefits from skipping
thrust?** in the retained Reinforcement learning collection.

* Both private CPU builds reused all 64 timing fits, ran only 64 new
  evaluations, left zero builds and verified 448-product backups.
* In each copy the verifier reconstructed 2,621,440 commands and
  checked 131,072 paired case scores. The two original conditions
  reproduced F10 actions and scores exactly for every subject.
* Across the two copies, 384 fit, feedback and swap identifiers were
  distinct. All model, array and score digests and paired summaries
  matched. The 66 focused tests passed.
* In the 335-study Map, all 64 new scores led to their original
  timing fits, revisions and recipes at 390 and 1440 pixels.
  The Map carries the parent study and fit links. F10 decisions
  enter as a committed panel. The individual source evaluations
  are checked separately against the full export by the verifier.
  The smaller score export alone cannot establish that connection.

The full evidence directory is steering-swap-2027-01-01 in the local
Tuldok Research archive. The desktop copy is under Reinforcement
learning/Steering swap.
