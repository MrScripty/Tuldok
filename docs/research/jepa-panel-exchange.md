# Why did the center-only teacher help so much more in twelve pairs?

**The difference followed both the trained models and the calibration
data. Swapping the test plumes alone changed little.** In the [original teacher experiment](https://github.com/MrScripty/Tuldok/pull/546), letting JEPA's teacher see only the future center
cell reduced sharp-plume density error by 0.07 percentage points in
six pairs and 2.60 points in twelve. We kept all 72 models frozen
and exchanged the data used to read and measure their predictions.

Consider the original six pairs. Give those models the other 64 test
families and the improvement moves from 0.07 to 0.11 points. Keep
their original test families and change only the 32 ordinary families
used to learn the readout. The improvement rises to 0.95 points.
The center-only teacher benefits more from the second calibration set
than the full teacher does. Neither network has had a training update.

## All eight combinations

First and second refer to the data from the six-pair and twelve-pair
studies respectively. The three model columns give relative density
error in percent. A positive gain means the center-only teacher
improved on ordinary JEPA. Differences use unrounded results.

| Fit pairs | Calibration | Test | Direct | JEPA | Center | Gain in points |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 6 | First | First | 25.54 | 30.18 | 30.11 | 0.07 |
| 6 | First | Second | 26.06 | 31.07 | 30.96 | 0.11 |
| 6 | Second | First | 25.05 | 29.23 | 28.29 | 0.95 |
| 6 | Second | Second | 25.62 | 30.19 | 29.00 | 1.19 |
| 12 | First | First | 26.89 | 31.50 | 30.49 | 1.01 |
| 12 | First | Second | 27.47 | 32.38 | 30.99 | 1.39 |
| 12 | Second | First | 26.38 | 30.29 | 28.17 | 2.13 |
| 12 | Second | Second | 26.94 | 31.18 | 28.58 | 2.60 |

Direct training still had the lowest mean density error in all eight
combinations. The experiment accounts for the change in the benefit
of restricting the teacher. The reason direct training leads on density
remains open.

## How much followed each change?

We switched the trained models, calibration families and evaluation
families in all six possible orders. Averaging the four conditional
changes for each factor with their order frequencies divides the
2.53-point difference as follows.

| Factor switched | Contribution in points | Share | Range across settings |
| --- | ---: | ---: | ---: |
| Trained models | 1.19 | 47.1% | 0.94 to 1.41 |
| Calibration families | 1.06 | 42.0% | 0.87 to 1.22 |
| Test families | 0.28 | 10.9% | 0.04 to 0.48 |

All twelve conditional switches increased the gain. No single
factor accounted for a majority under the [declared rule](../plans/single-computer-ai-research/w61-panel-exchange.md).
The trained-model contribution cleared the rule in only seven of
the 18 single-seed omissions. Its size cannot tell us whether the
training scenes or the initialization and sampled windows mattered
more. More pairs by itself is not an explanation.

The percentages describe this contrast under one convention for
sharing interactions. They are neither population estimates nor
shares of overall model error. The same held cases have been examined
before. The [full scores](jepa-panel-cells.csv) and
[contributions](jepa-panel-effects.csv) include both plume widths,
the radial teacher and three ways of estimating edge strength.
The metric `field` scores density, `raw` directly predicts edge
strength, `components` combines signed slopes and `density` calculates
strength from the predicted field. See the [original readout study](jepa-readouts.md)
for the distinction.
