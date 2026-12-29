# Does the readout change which plume model wins?

**Yes, on average.** On fresh sharp plumes, JEPA had 2.57 percentage
points less error when a linear readout learned gradient strength
directly. When the readout predicted density and we calculated the
gradient, the direct model had 4.51 points less error. Both models
improved substantially with the known calculation.
See the [motion correction test](jepa-command-motion.md) on these same trained pairs and the twelve-pair replication.


| Plumes | What the readout learned | JEPA | Direct | JEPA minus direct |
| --- | --- | ---: | ---: | ---: |
| Sharp | Gradient strength | 54.93% | 57.51% | −2.57 points |
| Sharp | Density | 35.13% | 30.62% | +4.51 points |
| Ordinary | Gradient strength | 44.92% | 49.50% | −4.59 points |
| Ordinary | Density | 25.46% | 21.05% | +4.42 points |

The planned change in the gap on sharp plumes was **+7.08 points**
with a paired 95% t interval of **+0.67 to +13.49**. It cleared
both criteria below. The change was positive for all six seed pairs.
The individual sharp-panel gaps are less certain. Their descriptive
95% intervals were −6.41 to +1.26 and −0.62 to +9.64 points.
The experiment supports a change in relative performance. Either
ranking by itself could be sensitive to the six seeds.

This matters when assessing a representation. A linear prediction of
gradient strength and a linear prediction of density followed by
a nonlinear calculation ask different things of the same features.
The latter also assumes we know the calculation and have density
labels. A claim of general JEPA superiority would go beyond this test.
See [all six pairs and unrounded errors](jepa-readouts.json).

## Protocol for W17

A frozen model predicts the next plume state. We want the strength
of its fronts, measured by the magnitude of a centered periodic
density gradient. Is the apparent JEPA advantage on this transfer
task sensitive to whether we teach the readout the operator?

Use six matched pairs of existing JEPA and direct density training
runs with seeds 71, 83, 97, 109, 127 and 139. Rebuild without tuning.
Give both methods the same 32 ordinary calibration families
(4,000,000 through 4,000,031) and no evaluation labels. Fit an
affine ridge regression with penalty 0.01 and a free intercept to
each model's 16 predicted features. Either fit the gradient magnitude
directly or fit density and apply the known operator afterwards.
Both targets come from exactly the same density frames. Neither
method uses the original model head. Preserve raw predictions.

Use fresh families 5,000,000 through 5,000,063 with both futures and
the same actions for ordinary and half-width initial plumes. Score
relative L2 per future and average within family, then across families.
The primary result on sharp plumes is the JEPA minus direct error gap
using the known operator minus that gap when learning magnitude.
Require a change above one percentage point in absolute value and
a two-sided paired 95% t interval across six seed pairs excluding zero.
Report both gaps separately to check for any ranking reversal.
Ordinary plumes and the individual method errors are descriptive.
Inference is conditional on the fixed calibration and test families
and assumes independent, approximately normal paired differences.

Verify no initial state overlap, check original model bytes and
independently recompute the readouts, predictions, scores and
interval. Use one CPU thread per trainer with CUDA hidden. Preserve
the complete project and test that a fresh build reproduces it.

## Verification and workflow findings

The protocol at 5707a94f preceded both runs. On December 28, 2026
we used Tuldok 1ec55437 from [the paired change PR](https://github.com/MrScripty/Tuldok/pull/400)
and private study 13072ba with Python 3.12.3 and PyTorch 2.14.0+cpu.
Both builds produced 26 successful runs in separate local PostgreSQL
databases. The model files matched all 12 original weights byte for
byte. Initial field hashes excluded overlap with training and prior
evaluation panels. The only shared families with the earlier width
study were the intended 32 calibration families.

The audit regenerated the fields and actions, solved the two readouts
with augmented NumPy least squares, computed gradients with wrapped
padding and checked all 6,144 individual errors per build. It reproduced
the paired changes and intervals within 1e-9 absolute and relative
tolerance. All saved arrays and tensors matched across builds.
The packaged repeat script independently reproduced the result from
the saved source. Repeats add no new training seeds.

With one pair of direct and JEPA evaluation run IDs per seed, the
following command measured the planned change. Supply the six
`--pair DIRECT_RUN JEPA_RUN` arguments in `pairs` in that order.

```bash
tu uncertainty "$PROJECT" sharp --unit fit --interval-method paired-t \
  --change method magnitude density --require-interval "${pairs[@]}"
```

The output gave the change within each model and the change in the
gap. To see the reversal we also needed the four errors in the first
two rows above. Using `--group-by method` instead gave one weighted
average across methods. The audit reconstructed the table from the
saved results.

That extra work led to [a change in the paired report](https://github.com/MrScripty/Tuldok/commit/b8ed9c01e0469b98786996dd7392befab16ff0ad).
We ran the same command on the same evaluations. It now shows both
method labels, the four means and the two gaps beside the change.
On both panels all six quantities matched the independent calculation
within 1e-12. All existing JSON values, including the interval and
the original run references, were unchanged.

The local research library entry `jepa-readouts-2026-12-28` includes
a seed viewer. The archive on OrangeCream contains both Git bundles,
the Tuldok source, weights, raw forecasts, reports and audit code.
After extraction we verified all 314 checksums, cloned and checked
both repositories, verified both product inventories and reran the audit.
The adjacent `-comparison` directory contains the updated Tuldok
source, reports and a script to check the differences.
