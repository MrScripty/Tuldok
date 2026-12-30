# Why did the six pairs respond differently to the teacher change?

The six-pair and twelve-pair experiments used different plumes and
different random seeds. We trained the **same starting models on both
sets of training plumes**. One model, JEPA at seed 97, predicted sharp
density unusually well with the full teacher on *both* training sets.
Restricting its teacher to the central cell consistently made it worse.
With only six pairs, that single result had considerable influence.

## What changed when the training scenes moved?

The table gives the reduction in sharp density error from restricting
the teacher, in percentage points. Higher is better. The first panel
uses the original six-pair calibration and test plumes. The second uses
those of the twelve-pair replication. Compare down a column to hold
both readout and evaluation data fixed.

| Seeds | Training scenes | First panel | Second panel |
| --- | --- | ---: | ---: |
| Six | First | +0.07 | +1.19 |
| Six | Second | −0.08 | +1.69 |
| Twelve | First | +1.05 | +2.82 |
| Twelve | Second | +1.01 | +2.60 |

Take the first column. Swapping only the training scenes in the
original six pairs changed the effect by −0.15 points. Keeping their
training scenes and switching the seeds changed it by +0.98 points.
Changing the scenes could help or hurt depending on the other choices.

The [previous exchange](https://github.com/MrScripty/Tuldok/pull/548)
attributed 1.193 points of the overall 2.533-point difference to the
trained models. We split those 1.193 points while preserving the earlier
weights on calibration and test panels. **1.164 points followed the
seed group and 0.029 followed training scenes.** The other contributions
remain 1.064 from calibration and 0.276 from test families. The small
average for training scenes hides changes from −0.215 to +0.495.

## Why seed 97 matters

All eight seed-group switches increased the benefit of a center-only
teacher. The [predeclared test](../plans/single-computer-ai-research/w62-training-scenes.md)
also required this after omitting any one paired seed. **It failed
once, when 97 was omitted.** The fitted-cohort difference fell from
1.193 to 0.291 points, the seed contribution fell to 0.253 and one
conditional change was −0.039. Both training assignments for seed 97
were removed together. We retain it in the main result.

Looking at that seed after the test, the full teacher beat the
center-only teacher by 3.04 to 4.99 points across all eight combinations
of training, calibration and test data. On the first training set,
averaging the four calibration and test pairings equally gave errors of
25.72% with the full teacher and 29.67% with the center. On the second,
they were 25.60% and 29.45%. The advantage persisted after changing
the plumes. This is a diagnostic on an influential seed. A follow-up
could hold initialization fixed while swapping the sampling stream,
then reverse the intervention.

## Does this explain the density and magnitude reversal?

It narrows the possibilities. In **every one of 16 combinations**
of seed group, training, calibration and test data, direct supervision
won on mean sharp density by 3.78 to 5.01 points. JEPA won on learned
gradient magnitude by 0.95 to 5.77 points. When the gradient was
calculated from predicted density, direct training won by 4.10 to
5.53 points. When a probe predicted the two signed gradient components
and we took their magnitude, JEPA won by 17.42 to 22.28 points.
The rankings held on ordinary plumes too.

The choice of readout still reverses the ranking. These data swaps
did not erase it. The mechanism inside the learned representation
remains unresolved. Seed group includes initialization and sampled
window indices. Training scenes include actions and which scene is
assigned to each index. Increasing the number of pairs alone was
never the intervention. The same fits and families appear in many
cells and those cells are dependent.

See the [cell means](jepa-training-cells.csv), [factor effects](jepa-training-effects.csv)
and [individual sharp density comparisons](jepa-training-seeds.csv).
