# Which part of a plume forecast changes the winner?

**The broad spatial pattern carried most of the advantage in both
directions.** On sharp plumes JEPA predicted front strength better when
the readout learned that quantity directly. Direct training did better
when we predicted density first and calculated front strength from it.
Exchanging the broad patterns between their predictions was enough to
transfer most of each advantage. This remained true after removing the
spatial average from the exchange.

There is a practical distinction here. If the goal is simply to minimize
front-strength error, **direct training followed by the known density
operator was best among the four original combinations** on both sharp
panels. JEPA's advantage was within the harder task of asking a local
linear readout to infer front strength on its own.

## What changed when we exchanged the predictions?

We reused the [original study](jepa-readouts.md) and its replication.
Each pair saw the same evaluation families and commands. We held the
models and truth fixed. On a periodic 24 × 24 grid we separated patterns
with wavelengths of at least four pixels from finer detail. We then
exchanged components between the two models for each individual forecast.

On the learned route we mixed predictions of front strength. On the
density route we mixed density fields **before** calculating gradient
magnitude. Both routes then scored the same true front strength. Each
entry below is mean relative L2 error in percent on sharp plumes.
Lower is better. The two middle columns are diagnostic combinations.

| Pairs | Prediction route | Direct | Direct broad, JEPA fine | JEPA broad, direct fine | JEPA |
| ---: | --- | ---: | ---: | ---: | ---: |
| 6 | Learned | 57.51 | 58.74 | 53.67 | 54.93 |
| 12 | Learned | 59.07 | 59.99 | 53.79 | 54.79 |
| 6 | Via density | 30.62 | 31.18 | 35.09 | 35.13 |
| 12 | Via density | 30.54 | 31.10 | 35.42 | 35.48 |

Take the twelve-pair learned result. Starting with direct training,
substituting JEPA's broad pattern reduced error by 5.28 percentage
points. Adding its fine detail back cost 1.00 point. Swapping in the
opposite order gave a similar result. In every one of the 18 pairs,
JEPA's fine detail hurt this score in at least one order. The result
depends on width. On ordinary plumes the mean effect of adding JEPA's
fine detail was slightly favorable in both cohorts.

On the density route, starting with JEPA and substituting direct's
broad density pattern cut front-strength error by 3.95 and 4.38 points
in the two cohorts. Substituting only direct's fine detail first saved
0.04 and 0.06 points. The same broad advantage also appeared when
scoring density itself. Individual fits varied. Broad substitution met
the [two-order criterion](../plans/single-computer-ai-research/w54-spatial-bands.md)
on this route in five of six and nine of twelve sharp pairs.

## Could a bias in the average explain this?

After the initial result we ran two controls. We exchanged the spatial
average alone, then the varying broad pattern alone. Here each range
shows the two swap orders in percentage points of improvement. It is
not a confidence interval.

| Sharp panel | Full gain | Average alone | Varying broad pattern alone |
| --- | ---: | ---: | ---: |
| 6 learned, toward JEPA | 2.57 | 1.47–1.51 | 2.30–2.37 |
| 12 learned, toward JEPA | 4.28 | 1.54–1.63 | 3.60–3.69 |
| 6 via density, toward direct | 4.51 | 0 | 3.95–4.47 |
| 12 via density, toward direct | 4.93 | 0 | 4.38–4.88 |

The average helped on the learned route. It disappeared under the
spatial derivative, as expected. In both cohorts and on both routes,
the varying broad pattern alone delivered more than half of the gain
in either order. Effects depend on the other components. Adding the
isolated effects together would overstate the benefit.

These interventions locate a difference in the frozen predictions.
They do not establish why training produced it, separate calibration
from the backbone, or show that a single network could produce the
mixed forecasts. The same families and seeds were analyzed previously.
Rebuilds verify reproducibility and add no independent observations.

[All 36 summaries](jepa-spatial-bands.csv) use fractional errors. Each
future receives equal weight within its family, then each family within
a pair and each pair within its cohort. Gain is oriented toward JEPA for
learned magnitude and direct otherwise. Interaction is full gain minus
both first substitutions. Adverse counts include any fit harmed in
either order. See the [repeat procedure](../plans/single-computer-ai-research/w54-spatial-bands.md#reproduction).
