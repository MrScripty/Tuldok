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

## Results on 1 January 2027

**Position met the criterion under both conventions for the countdown
fits.** Read the [example and explanation](../../../examples/model-families/scale/README.md)
alongside the [measurements](f16-results.json). For each radius, the
gap is the loss from moving position minus the loss from moving
velocity. A positive gap means moving position cost more.

| Radius | Countdown, equal | Countdown, local | Constant, equal | Constant, local |
| ---: | ---: | ---: | ---: | ---: |
| 0.25 | +0.00001773 | +0.00002149 | +0.00001199 | −0.00001815 |
| 0.50 | +0.00007808 | +0.00009006 | +0.00005844 | −0.00003067 |
| 1.00 | +0.00024442 | +0.00025663 | +0.00022105 | +0.00001875 |

The primary gap was positive on 18 seeds, negative on four and
zero on ten. Omitting one seed at a time gave means from 0.00006300
to 0.00009578. The local comparison had 17 positive, five negative
and ten tied, with means from 0.00007231 to 0.00010473. The result
persisted at both other radii for countdown. The control was sensitive
to the scaling convention. Its equal-distance gap at 0.5 barely
stayed positive when dropping one seed (minimum about 4e-9).
Its intact veto already cost 0.00002828 more than doing nothing.

Each by_seed array follows seeds 201 through 232. The x and v effects
are losses relative to the intact veto. The changed counts are over
32 × 512 × 2 signed probes per arm, including unchanged singletons.
After seeing the first copy's effects, we partitioned the losses by
added, removed and retimed vetoes at radius 0.5. The extra analysis
uses the saved episodes without another evaluation. Retiming accounted
for 0.00004709 of the primary gap. Removing vetoes contributed
0.00004726 and adding vetoes offset 0.00001627. Counts and signed
contributions reconcile separately in all four conditions on both
arms. These are descriptive partitions of the same decisions.

## Verification and retention

Protocol 0d09b5b5 and evaluator 5d6e4040 preceded scoring. The two
restores used Tuldok 4a1fea2f, study 50ff5ee3, PostgreSQL 16,
Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5 and SafeTensors 0.8.0.
Each reused 64 fits, ran 64 evaluations, replanned with zero builds
and verified a 768-product backup. Per copy the independent replay
checked 7,864,320 physical commands, 786,432 perturbed decision times,
163,840 readings and all 64 links to earlier fits. All numeric reports
and episode array hashes agreed across 384 distinct producer IDs.
All 92 steering and saved comparison tests passed. As a separate check, the by-arm CLI
at 567bef04 agreed exactly with all 420 means, individual effects
and leave-one-out endpoints in each export, including the near-zero
control bound. Counts of positive, negative and tied changes matched.

The private archive is steering-scale-2027-01-01. In the desktop
library open **Reinforcement learning / Steering scale**. The
model-families branch study/steering-scale descends from
study/steering-cues. The 340-study Map linked it to that parent
and all 64 original fits. An isolated headless Chromium check at
390 and 1440 pixels followed every score to the correct run, recipe
and revision, then checked reload and logout. The test used a private
loopback workspace with GPU and browser sandbox disabled, 32 GiB
shared memory mount and a 230-second timeout. Human usability is open.
