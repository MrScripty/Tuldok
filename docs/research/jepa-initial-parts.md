# Which initial weights explain the result at seed 97?

**Both parts mattered for sharp density.** When we replaced the initial
encoder, the full teacher lost some of its lead on every swap. The same
thing happened when we replaced the predictor. Which change mattered
more depended on whose weights we used.

We followed up the [weights and windows study](jepa-seed-97.md).
It found that the starting weights explained much of the influence
of one pair on a six-pair average. To find out which part mattered,
we kept the training examples in exactly the same order. For each of
five other seeds we changed the starting encoder, the predictor, or
both. Each model trained from scratch for 687 updates. The teacher
started as a frozen copy of the encoder and followed it during training.

## What changed in the two models?

Each cell below is mean relative density error on 64 sharp plume
families. We gave both futures equal weight within each family. Lower
is better. The full teacher sees a neighborhood around each cell.
The center-only teacher sums the filter weights at its center.
A negative gap favors the full teacher.

| Starting weights replaced | Full | Center only | Full minus center, points |
| --- | ---: | ---: | ---: |
| None | 26.05% | 30.64% | −4.59 |
| Encoder and teacher copy | 27.32% | 28.86% | −1.54 |
| Predictor | 28.61% | 30.13% | −1.52 |
| Both | 29.59% | 29.35% | +0.24 |

The last three rows average the same five alternatives. Switching
the encoder improved the center model by 1.78 points while worsening
the full model by 1.27. Switching the predictor mainly hurt the
full model, by 2.55 points. Similar changes in the gap arose from
different changes in the two models.

## Why neither part explains most of the effect reliably

With seed 71, replacing the predictor moved the gap by 6.07 points,
enough to reverse the winner. The encoder moved it by 2.26. With
seed 127 the encoder moved it by 6.75 points, enough to reverse the
winner, and the predictor moved it by only 0.92.

Across all five swaps, both single changes exceeded half the joint
shift. Removing 127 lowered the encoder share to 45%. Removing 71
lowered the predictor share to 48%. Neither passed the
[predeclared stability check](../plans/single-computer-ai-research/w64-initial-parts.md).
The two shares overlap. Adding the separate shifts would overstate
the actual joint change by 1.28 points.

## Does the target matter?

These numbers are changes in the gap from the original pair. Interaction
is the joint shift minus the two separate shifts, calculated before rounding.

| Target | Encoder | Predictor | Both | Interaction | Passed stability check |
| --- | ---: | ---: | ---: | ---: | --- |
| Sharp density | +3.05 | +3.07 | +4.83 | −1.28 | Neither |
| Ordinary density | +1.65 | +1.22 | +2.55 | −0.32 | Encoder |
| Sharp edge magnitude | +1.17 | +4.36 | +3.63 | −1.90 | Neither |
| Ordinary edge magnitude | +0.71 | −0.51 | +1.87 | +1.67 | Neither |

Only sharp density was primary. For ordinary density the encoder
passed after every omission. For sharp edge magnitude the predictor
had a large mean effect but seed 109 moved the gap the opposite way.
On ordinary edge magnitude the two single changes nearly canceled,
yet changing both moved the gap by 1.87 points. This is a reason to
test combinations before attributing a result to a single part.

This intervention isolates the starting components for two JEPA
teachers on one window sequence. The readouts were fitted anew on
the same 32 ordinary calibration families. We have yet to separate
the teacher copy from the encoder, or establish which learned features
changed. The [calibration and test panels](jepa-panel-exchange.md)
also mattered in the wider six-versus-twelve comparison. These
reused seeds and scenes cannot establish a general JEPA effect.

[All 64 comparisons](jepa-initial-parts.csv) ·
[Build the study and check the replay](../plans/single-computer-ai-research/w64-initial-parts.md#reproduction)
