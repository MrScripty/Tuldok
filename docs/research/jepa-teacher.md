# Which plume signals depend on what the JEPA teacher sees?

**The teacher's view of direction mattered for learning signed slopes.**
We trained the same student against a teacher that could no longer
distinguish a future patch from its quarter turn. With the resulting
features, a linear predictor of horizontal and vertical slopes became
much worse in every paired fit. Yet a predictor trained to estimate
edge strength directly kept its advantage on sharp plumes.

This separates two ways to predict the same physical quantity. A
steep edge remains steep when rotated. The horizontal and vertical
changes can switch places or reverse sign. A teacher that gives
rotated patches the same target removes one reason for the student
to encode that distinction at a single point.

## Intervention

The student sees the current density and eight velocity fields. In
ordinary JEPA the teacher sees a 3×3 patch of the future density at
each location. The teacher's parameters follow a moving average of
the student's encoder. We projected only the teacher's spatial filter
when constructing its training target.

* **Radial** keeps the center and separately averages the weights on
  the four sides and four corners. The teacher still sees local contrast.
* **Center** assigns the entire weight sum to one cell. This removes
  neighboring information too.

Both preserve a fixed filter's response to a constant field. We kept
the original direct density training as a separate reference. All
models started from scratch. No training arm saw the test results.

## What changed on sharp plumes?

Mean relative error in percent, lower is better. Each row uses the
same calibration families and held cases across all four columns.
The first three tasks estimate gradient magnitude. Only the fourth
scores the density field itself.

| Task | Pairs | Direct | JEPA | Radial | Center |
| --- | ---: | ---: | ---: | ---: | ---: |
| Predict signed slopes, then take magnitude | 6 | 66.55 | 46.60 | 72.61 | 73.49 |
| | 12 | 66.08 | 44.27 | 73.90 | 74.81 |
| Predict magnitude directly | 6 | 57.51 | 54.93 | 54.98 | 54.60 |
| | 12 | 59.07 | 54.79 | 53.83 | 53.87 |
| Predict density, then calculate magnitude | 6 | 30.62 | 35.13 | 35.76 | 36.73 |
| | 12 | 30.54 | 35.48 | 34.88 | 33.34 |
| Predict density | 6 | 25.54 | 30.18 | 30.23 | 30.11 |
| | 12 | 26.94 | 31.18 | 29.95 | 28.58 |

For signed slopes the original JEPA advantages were 19.95 and 21.81
percentage points. Radial training raised error by **26.01 points**
(range 20.08 to 36.58) and **29.63 points** (19.16 to 40.75).
Both changes exceeded half the original advantage even after omitting
any one seed pair. In fact the mean ranking reversed. Center-only
training raised error by 26.89 and 30.54 points.

The scalar magnitude result behaved differently. With radial training
the mean error moved by +0.05 and −0.97 points. Even removing the
neighborhood entirely left the mean advantage intact. A model can
recognize a steep edge without making its direction easy to recover.

**The density gap remains open.** Center-only training closed 2.60 of
4.24 points in the twelve pairs, yet only 0.07 of 4.65 points in the
six pairs. Even in the larger cohort seeds 227, 233 and 269 got worse.
Neither intervention consistently closed half the deficit in magnitude
calculated from predicted density. That calculation still beat both
learned approaches on average for every training arm.

## Ordinary plumes give a useful counterexample

| Task | Pairs | Direct | JEPA | Radial | Center |
| --- | ---: | ---: | ---: | ---: | ---: |
| Signed slopes to magnitude | 6 | 51.53 | 31.92 | 77.97 | 78.94 |
| | 12 | 54.41 | 33.24 | 79.13 | 80.83 |
| Learned magnitude | 6 | 49.50 | 44.92 | 45.90 | 48.70 |
| | 12 | 49.52 | 45.94 | 45.48 | 48.19 |
| Density to magnitude | 6 | 21.05 | 25.46 | 27.04 | 27.35 |
| | 12 | 21.32 | 27.31 | 27.28 | 25.93 |
| Density field | 6 | 13.53 | 16.38 | 16.78 | 16.61 |
| | 12 | 14.22 | 17.92 | 17.35 | 16.41 |

Center-only training hurt learned magnitude on ordinary fields in all
18 comparisons, closing more than half the average advantage in each
cohort and every single deletion. Removing direction alone failed this
criterion. Neighborhood information therefore matters differently on
the two panels. The training intervention also changes signal variance,
frequency response and later teacher weights. We cannot isolate which
of these effects caused the density result.

## How to check this

[Run the study and independent verifier](../plans/single-computer-ai-research/w60-teacher-neighborhood.md)
or inspect the [per-seed errors](jepa-teacher.csv). The CSV gives
fractions. Its metric names are `components`, `raw`, `density` and
`field` in table order. The full analysis uses 72 training runs and
two previously examined cohorts. Replaying all 72 in fresh storage
checks reproducibility. It supplies no additional independent fits.

See the [original readouts](jepa-readouts.md) and the
[spatial access test](jepa-spatial-access.md) for the earlier evidence.
