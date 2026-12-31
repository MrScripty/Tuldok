# Why does JEPA gain so much ground on low-mass plumes?

**The largest part of the change comes from what the models predict
when there is no plume.** When the starting field contains no material,
the correct future density and gradient are zero everywhere. The
learned gradient readout still returns a pattern. As the signal
shrinks, this background makes a bigger difference to direct training
than to JEPA.

We tested the same 12 frozen pairs on 256 new simulated families.
We left the shape at step 8 intact, changed how much material it held,
then simulated both possible commands to step 16. Each score is
the average relative error of the field. Lower is better.

| Material remaining | Direct training | JEPA | JEPA lead in points |
| --- | ---: | ---: | ---: |
| Full | 49.56% | 46.59% | 2.97 |
| 75% | 51.45% | 47.67% | 3.78 |
| 50% | 58.80% | 51.18% | 7.63 |
| 25% | 95.69% | 68.90% | 26.79 |
| Matched to the narrower plume in each family | 84.71% | 63.39% | 21.32 |

A growing lead accompanied higher relative error for **both** methods.
Each family in the matched row had the amount of material it would
have held if we had halved its initial width. We kept the ordinary
shape to isolate the effect of changing the amount.

## What if we remove the empty prediction?

Suppose one quarter of the material remains. A forecast that varies
linearly between the empty and full inputs would contain three quarters
of the empty prediction. Subtract that portion from the actual forecast.
Use each family's own fraction for the matched comparison below.

| Correction at matched mass | Direct training | JEPA | JEPA lead in points |
| --- | ---: | ---: | ---: |
| None | 84.71% | 63.39% | 21.32 |
| One constant per fit, obtained with no material and zero velocity | 65.96% | 55.90% | 10.05 |
| Mean of the empty prediction under the actual command | 61.64% | 54.00% | 7.64 |
| Entire empty prediction under the actual command | 51.83% | 50.01% | 1.83 |

Each subtraction reduced average error for every one of the 24
frozen fits. A constant helps. Matching the command and retaining
spatial variation helps further on average. These are exploratory
interventions. The amount removed is known in this experiment.
Applying this as a correction to an arbitrary observation would
require a justified reference scale.

## What else changed?

Even the simulator responds differently at lower density. Its
diffusion coefficient varies with density, which our first attempt
overlooked. An assertion stopped that attempt before model scoring.
We kept the failed revision and checked the simulated futures
against a second implementation of the transport update.

The [declared analysis](../plans/single-computer-ai-research/w74-empty-response.md)
accounts for the 18.35-point increase in JEPA's lead at matched mass.
Changing the target and its normalization while proportionally scaling
the forecasts contributed −0.27 points. The empty prediction contributed
+18.17 points. Departures from linear prediction contributed +0.45.
These values average two orders of introducing the prediction effects.
The subtraction experiment above removes the empty term last, so
its effect can differ.

**Density still favors direct training.** At matched mass, density
errors were 22.55% for direct training and 25.97% for JEPA. Computing
gradient magnitude from those density forecasts also favored direct
training, 25.44% versus 30.73%. The 21.32-point JEPA advantage applies
only when learning magnitude directly.

This explains the growth of one gap in the
[width and mass experiment](https://github.com/MrScripty/Tuldok/pull/619).
It leaves open why the representation or fitted readout generates the
background, why the original cohorts of six and twelve pairs differed,
and whether training with empty examples would help. The families
share models, and both commands for a family share an observed history.
