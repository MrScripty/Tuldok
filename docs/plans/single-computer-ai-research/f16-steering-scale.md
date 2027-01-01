# F16 · Does the scale of a perturbation explain the steering result?

## Protocol before evaluation

In [Steering cues](https://github.com/MrScripty/Tuldok/pull/697),
exchanging positions cost more than exchanging velocities. The
distances moved were different. Does that ordering survive when
we change each input by the same distance in network coordinates?

Recover both studies at 26d73476. Keep all 32 pairs of fits and draw
a new panel of 512 mirrored starts (717199). Group the original
orientations by their ten signed zero-clock commands within each
fit. At each step on these paths compute the population standard
deviations a and b of the two network inputs x and 5v within group.

- **Equal distance**, primary. Move one input by half the geometric
  mean of a and b. This fixes the distance across inputs for each
  vehicle at each step. A zero spread in either input gives zero
  displacement for both.
- **Local variation**, secondary. Move one input by half its own
  standard deviation. Check both conventions also at one quarter
  and one full unit of their respective scales.

For each axis apply each sign separately, keeping it fixed until
the first veto. Average the two savings equally. Only the late gate
at −10/19 sees altered readings. Keep the actual state, cost and
proposed commands intact until the first suppressed thrust. Then
resume ordinary feedback. A missing veto saves zero. Compare with
the intact gate. Include singleton groups and vehicles with no
thrust. Reflections check symmetry and add no observations.

Average original minus intervened cost over starts within fit. The
primary gap is savings after moving velocity minus savings after
moving position on countdown fits. Report greater harm for position
if its mean loss from intact is positive, positive gaps outnumber
negative gaps and all 32 means leaving out one seed are positive.
Apply the reverse rule for velocity. Otherwise leave it unresolved.
Use the same rule descriptively for local scaling. Report ties,
both losses, decision changes, smaller and larger displacements,
and constant-trained fits separately. No population claim. Testing
these two scales cannot prove the explanation for the earlier
donor swaps. Perturbed states can still lie outside training support.

## Checks

Use two independent PostgreSQL restores. Require 64 evaluations per
copy with all fits reused, two CPU workers, one math thread each,
4 GiB and no swap. Reconstruct commands, spreads, first vetoes,
savings and links to parent fits independently. Require exact
actions and times, physical savings within 1e-5, saved measurements
and paired comparisons within 1e-12. Compare numeric outputs with
distinct run identities. Verify both backups and follow the study
parent and 64 evaluation links in the research Map.
