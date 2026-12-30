# Is the plume in the wrong place or just too faint?

**Changing the strength alone left the ranking intact.** We tested
36 frozen models from the [six-pair study](jepa-readouts.md) and
[its twelve-pair replication](../../examples/plume-jepa/REPLICATION.md)
on the same 64 new plume families. On sharp plumes, giving JEPA the
directly trained model’s broad pattern
removed most of its density disadvantage. Giving it only that model's
strength made the error slightly larger.

The answer depends on how we predict the front. With a learned local
readout, JEPA again predicted **gradient magnitude** more accurately on
average. A more accurate approach in both cohorts was to predict density
with direct training and then calculate the gradient magnitude. On the
twelve-pair sharp panel the mean errors were 54.84% for JEPA's learned
front, 58.54% for direct's learned front, 35.49% for JEPA via density
and 30.58% for direct via density.

A [follow-up using only one cell](jepa-signals.md) tests whether
the learned estimate adds useful information beyond local density.
Changing the calibration width changed the winner for a combined predictor.

## Exchange predictions without changing the models

On a periodic 24 × 24 field, keep the mean and details finer than four
pixels fixed. For the remaining broad pattern separate the L2 norm
(strength) from the field divided by its norm (shape and position).
Give the model with higher average error the other model's normalized
pattern or its strength, one at a time. Also try both exchanges in the
opposite direction. For the calculated front we always intervene on
density **before** computing the gradient. We never feed a true future
to a model.

Each number is in percentage points of relative L2 error on sharp plumes.
The gap is the mean error of the higher-error model minus the lower one.
The first value of each pair below is the reduction in the higher error.
The second is the increase in the lower error when exchanging in reverse.
Negative means an effect opposite to the overall advantage.

| Task | Pairs | Lower error | Gap | Pattern, forward / reverse | Strength, forward / reverse | Gap after calibration |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Learned front | 6 | JEPA | 1.62 | 0.86 / 1.28 | 0.79 / 1.08 | 1.46 |
| Learned front | 12 | JEPA | 3.71 | 2.78 / 3.15 | 0.04 / 0.32 | 3.98 |
| Front via density | 6 | Direct | 5.50 | 4.95 / 5.80 | −0.40 / −0.27 | 6.11 |
| Front via density | 12 | Direct | 4.91 | 4.52 / 5.19 | −0.37 / −0.19 | 5.35 |
| Density | 6 | Direct | 5.15 | 4.70 / 5.14 | −0.51 / −0.26 | 5.68 |
| Density | 12 | Direct | 4.04 | 3.82 / 4.15 | −0.45 / −0.27 | 4.42 |

Both pattern exchanges accounted for over half the original gap on
both primary routes in both cohorts. Strength failed that test.
The six-pair learned result is fragile. The forward pattern exchange
cleared half the gap by only **0.049 percentage point**. After seeing
that margin we dropped one paired fit at a time. Omitting 109, 127 or
139 separately caused the criterion to fail. Across the twelve pairs,
it survived every omission. So did both density comparisons in both
cohorts. The individual exchanges can interact and need not add to
the original difference.

## Can we fix it with calibration?

An exchange needs the other network. For a correction usable with
one network, fit a nonnegative scalar by least squares on the broad
component of **32 separate calibration families**. Give each model,
output field and plume width its own scalar. Use the same corrected
density for both density tasks. This helped several absolute errors,
but all sharp gaps retained their sign and over half their original
size. The density gap widened. This correction fits broad-field squared
error, a different objective from the final relative front error.

## Do impossible negative front strengths explain the result?

The first family plot revealed negative predictions of a nonnegative
quantity. As a follow-up we clipped learned front strengths at zero.
On sharp plumes JEPA produced more negative pixels. Removing them
**increased** its average lead, from 1.62 to 2.85 points in six pairs
and from 3.71 to 4.21 in twelve. This is an inference-time correction.
The original exchanges above use the unchanged predictions.

| Width | Pairs | Negative pixels, direct / JEPA | Direct error, raw → clipped | JEPA error, raw → clipped |
| --- | ---: | ---: | ---: | ---: |
| Sharp | 6 | 6.67% / 13.04% | 57.63% → 57.35% | 56.01% → 54.50% |
| Sharp | 12 | 5.06% / 6.65% | 58.54% → 58.40% | 54.84% → 54.19% |
| Ordinary | 6 | 3.70% / 6.41% | 49.02% → 48.97% | 44.38% → 44.27% |
| Ordinary | 12 | 2.68% / 2.94% | 48.85% → 48.82% | 45.11% → 45.07% |

## Limits

For ordinary plumes the strength intervention changed sign for density,
though its effect was still small. See [all conditions](jepa-pattern.csv)
in fractional units. Each future has equal weight within family, each
family within fit, and each paired fit within cohort. Both cohorts used
the same new test cases. This is a descriptive intervention on predictions.
It cannot separate displacement from deformation, tell us which update
caused a difference, or establish a general weakness of JEPA.

[Protocol and reproducibility checks](../plans/single-computer-ai-research/w55-pattern-strength.md)
