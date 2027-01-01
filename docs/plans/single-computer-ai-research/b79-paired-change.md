# B79 · Which policy benefits more from an intervention?

## Protocol before implementation

F8 compared the cost reduction when a steering policy respects
reflection with the reduction for a control policy. The saved seed
report required another script to compute a paired change and grade
the result. Earlier timing studies implemented their own sign tests.
Use these known results as regression fixtures only.

Extend the multi-metric reader and CLI by explicit request. Require
two comparable metrics in before and after order, exactly two arms,
matched directions, units and complete case and group identities.
Subtract at the individual reading level. Average within each case,
then within each seed, then equally over seeds. A positive change
means the candidate improved more. Keep ordinary requests unchanged.

Separate descriptive results from an exact two-sided sign test.
Require an explicit assumption of independent seed pairs, verified
inputs and no repeated fit tree across seeds for the test. The null
is an equal chance of either sign given a non-tie. Keep the p-value
absent or null for all ties. Label the assumption in both interfaces.
Do not turn a sign test into a conclusion about the mean or a
scientific pass.

Require both original and rebuilt steering reflection exports to
recover the 32 paired changes and mean within 1e-12, identical
directions and exact p-value. Check no extra evaluation reads,
both directions, grouped and permuted data, unequal case weights,
large offsets, shared fit evidence, missing links, altered files,
invalid requests, discovery and the CLI. Check the ordinary six
outcome reports still match the saved JSON byte for byte.

## Verification on December 31

Use the two complete [reflection exports](https://github.com/MrScripty/Tuldok/pull/662).
Each belongs with its own historical checkout. The clock is the
candidate. Its positive change measures how much more cost the
clock saves than the constant policy.

```bash
tu compare-saved-seeds "$project" "$outputs" reflection \
  --metrics zero symmetric --arms signal constant clock \
  --paired-change independent-seeds --limit 1
```

On each copy the reader verified all 64 scores and 64 fits. The 32
differences matched the independent F8 checker exactly. Average
differential savings were +0.000318982, positive for 15 seeds and
negative for 17 (two-sided p = 0.86005). The contrast and sign test
were identical between copies. The six-outcome report with input
checks and no paired change matched each prior CLI JSON byte for byte.

The additional contrasts below are exploratory. Switch from zero
to a fixed late reading with the same action rule in both arms.
Each row matched a separate calculation from the saved policy means
to within 1e-12 on both copies.

| Action rule | Extra cost saved by clock | Clock saved more | Constant saved more |
| --- | ---: | ---: | ---: |
| Original | +0.008311 | 25 | 7 |
| Center at origin | +0.005191 | 23 | 9 |
| Enforce reflection | +0.005290 | 24 | 8 |

The advantage of the late input persists after enforcing symmetry.
[Trace the first different command](b79_first_action.py) to locate
it. On each pair of mirrored starts the commands reflect exactly.
We count one trajectory per pair. Before the first disagreement,
the two readings have produced identical physical states. Afterwards
the same step can compare different positions and velocities.

| First disagreement | Clock starts | Clock saving | Constant starts | Constant saving |
| --- | ---: | ---: | ---: | ---: |
| Same commands throughout | 5,669 | 0 | 12,154 | 0 |
| Thrust under zero, coast under late | 7,942 | +0.005340 | 2,195 | −0.000060 |
| Coast under zero, thrust under late | 2,506 | −0.000066 | 1,834 | −0.000014 |
| Opposite thrusts | 267 | −0.000053 | 201 | +0.000005 |

Each saving is the sum of full trajectory cost reductions in that
row divided by all 16,384 starts for that training arm. The rows
add up to the arm's mean saving apart from rounding. Subtracting
the constant total from the clock total gives the third contrast
above. Starts within a fit are dependent. The two sets of 32
training seeds are paired and the rebuilt copy adds no new seeds.

The savings concentrate where the late policy coasts first. That
partition depends on the observed actions and includes all later
consequences. To isolate a decision, change which reading controls
coasting while holding the choice of thrust direction fixed.

### Replay and compatibility

Run in the CPU study environment with the root of the repository on
PYTHONPATH. The two private study directories each contain workspace
and outputs. Use trusted copies. The script checks reflection, aligns
scores by case and verifies that each seed's contributions reproduce
the new reader. Both complete results must match.

```bash
plan=docs/plans/single-computer-ai-research
PYTHONPATH=. python "$plan/b79_first_action.py" "$original" "$rebuilt"
```

The eight targeted suites passed 147 tests with private PostgreSQL 16.
An integration with 60a405ac and 2d935455 produced tree 504025f6.
It passed 13 additional checks and returned both ordinary and paired
reports byte for byte. The two branches carrying the same discovery
fix merged cleanly. The local paired-change-2026-12-31 archive retains
the JSON reports, calculation scripts and test logs.
