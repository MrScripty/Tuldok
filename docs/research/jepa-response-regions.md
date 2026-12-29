# Where does the JEPA density forecast go wrong?

**Fronts account for most of the difference, roughly in proportion
to how much changes there.** They covered 13.6% of the grid but
carried 74.7% of the true response energy. After the best possible
global rescaling, they contributed 71% and 73% of the two average
error gaps. The [planned test](../plans/single-computer-ai-research/w44-response-regions.md)
missed. We could not establish that JEPA has an unusual weakness
at fronts once we accounted for the signal there.

A follow-up helps explain why [rescaling the entire response](https://github.com/MrScripty/Tuldok/pull/451)
did so little for the overall gap. It narrowed the gap at the fronts
in 18 of 18 pairs and widened it in the background in 17 of 18 on
fresh sharp plumes. The two effects largely cancelled.

## What we measured

We kept the original six and twelve pairs of fits frozen and simulated
opposite steering commands on 128 fresh families. The response at each
cell is half the difference in density between the two futures at step
16. Error is the squared difference between predicted and true response,
summed over cells and divided by the mean squared norm of the two true
fields. This measures sensitivity to steering. The separate task of
[learning gradient strength](jepa-readouts.md) asks a different question.

For each prediction we chose the nonnegative multiplier that minimized
response error over the entire grid using the true answer. We held
the midpoint fixed. This diagnostic cannot be deployed. Both models
used the same regions in a family. A front reached half the peak
gradient magnitude in either true future. Of the remaining cells a
core cell reached a quarter of the peak density in either future.
Background includes low-density material.

| Region | Area | True response energy | Six pairs, JEPA minus direct | Twelve pairs, JEPA minus direct |
| --- | ---: | ---: | ---: | ---: |
| Front | 13.65% | 74.69% | 0.00961 | 0.00858 |
| Core | 6.11% | 16.90% | 0.00250 | 0.00228 |
| Background | 80.25% | 8.41% | 0.00135 | 0.00084 |

For each family let D be the whole gap after rescaling, F the front
contribution and S the fraction of signal in front cells. Compute
the products within each family before averaging. Brackets give 95%
paired t intervals over seed means conditional on these families.
The assumption is independent, approximately normal seed contrasts.

| Required positive contrast | Six pairs | Positive | Twelve pairs | Positive |
| --- | ---: | ---: | ---: | ---: |
| D | 0.01346 [0.00126, 0.02566] | 6 | 0.01170 [0.00107, 0.02233] | 10 |
| F − D/2 | 0.00287 [0.00092, 0.00483] | 6 | 0.00273 [0.00162, 0.00384] | 11 |
| F − S D | −0.00040 [−0.00203, 0.00122] | 3 | −0.00020 [−0.00211, 0.00171] | 6 |

Both last intervals include zero. That leaves uncertainty in both
directions. With a 40% or 60% threshold the mean excess over signal
weighting stayed between −0.00040 and 0 in each fresh sharp cohort.
On the original sharp scenes it was −0.00051 and +0.00029 at the main
cut. Ordinary-width versions of the fresh families gave smaller overall
gaps of 0.00431 and 0.00544. No panel adds independent training seeds.

## What the multiplier changed

After seeing the main result we compared the gap before and after
rescaling. Positive numbers below mean that the JEPA disadvantage
shrank. The full-field change was uncertain in both cohorts.

| Raw minus adjusted gap on fresh sharp scenes | Six pairs | Twelve pairs |
| --- | ---: | ---: |
| Front | 0.00258 [0.00162, 0.00354] | 0.00256 [0.00096, 0.00416] |
| Core | 0.00066 [0.00036, 0.00097] | 0.00054 [0.00027, 0.00081] |
| Background | −0.00266 [−0.00381, −0.00150] | −0.00214 [−0.00316, −0.00112] |
| All | 0.00058 [−0.00131, 0.00247] | 0.00096 [−0.00026, 0.00218] |

For example, in the twelve pairs mean JEPA front error fell by
0.00287 while background error rose by 0.00085. Direct improved by
0.00031 and 0.00128 respectively. Before rescaling, F − S D was
0.00172 [−0.00049, 0.00392] and 0.00159 [−0.00039, 0.00357].
These are exploratory contrasts on the same data. They cannot
locate a training cause. A useful next control is to remove all
material, keep the commands and measure any spurious response.

## Check the evidence

The [seed table](jepa-response-regions.csv) gives 18 paired rows per
panel and cut. Region columns alone are adjusted gaps. The suffixes
`raw` and `removed` denote the original gap and its reduction.
`direct` and `jepa` give each model's adjusted error, and `gain_direct`
and `gain_jepa` give its reduction. Area and energy are mean fractions.
Use the original W17 and W19 saved product directories for SIX and
TWELVE, new absolute paths for NEW and OUT, and a configured local
Tuldok store. From the repository root run

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=examples/plume-jepa
python "$p/prepare_regions.py" "$SIX" "$TWELVE" "$NEW"
git -C "$NEW" init
git -C "$NEW" add code project
git -C "$NEW" commit -m 'Freeze regional diagnostic'
tu connect "$NEW/project" cpu "$(command -v python)"
tu build "$NEW/project" steps/regions --yes
tu products "$NEW/project" --save-to "$OUT"
python "$p/verify_regions.py" "$SIX" "$TWELVE" "$OUT" "$OUT-means.csv"
```

We used Python 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5 and safetensors
0.8.0 with PostgreSQL 16.15. One trusted steering clone extended
with `--extend` and one standalone build took 31.6 and 29.1 seconds
for the diagnostic. The earlier steering and scaling runs retained
their IDs. Handoff edits scheduled zero builds.

Both exports produced identical tables. The verifier uses the original
weights and simulator with separate NumPy masks, projection and error
calculations. It checked all 123,516 populated rows per export to
1e-8 absolute and relative tolerance. Absent regions contribute zero.
Adding `--prior` with the W43 product directory checked raw whole-field
scores on the original families. The original seed means for raw and
adjusted errors also matched W43. A separate calculation from the CSV
matched 54 contrasts at the main cut including both interval endpoints
to seven decimal places. Replaying the computations tests repeatability.
It cannot establish that the same effects hold outside this simulator.
