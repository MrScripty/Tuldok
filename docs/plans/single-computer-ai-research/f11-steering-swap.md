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
