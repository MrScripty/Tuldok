# Do narrower training plumes hurt density recovery because they contain less material?

## What explains the reversal?

The clearest evidence points to **what the training objective makes
easy to extract at one location**. A front is where density changes
rapidly across space. Its strength is the length of the gradient.
The model trained to predict density gives a more faithful density
map. Once we calculate differences between neighboring locations,
that map gives the best estimate of front strength of the two original
methods. When a linear layer has to infer strength from features at
one location, the JEPA features work better on average.

In the [spatial access experiment](https://github.com/MrScripty/Tuldok/blob/a63175e3/docs/research/jepa-spatial-access.md)
we kept the trained networks, targets and examples fixed. Predicting
signed gradient components from the center features gave 44.27% error
for JEPA and 66.08% for direct training on twelve pairs of sharp test
plumes. Supplying aligned neighbor differences gave 35.53% and 30.41%.
Crossing the axes lost the benefit. Learning from a neighborhood also
favored direct training. The change toward direct occurred in all
six original and twelve replication pairs with aligned differences.
Both networks themselves use convolutions.

A [loss intervention](https://github.com/MrScripty/Tuldok/blob/977325b5/docs/research/jepa-density-loss.md)
also reproduced the tradeoff with the architecture and data held fixed.
[Matching calibration widths](https://github.com/MrScripty/Tuldok/blob/30e216b3/docs/research/jepa-calibration.md)
improved sharp scores without removing the reversal. The readout and
training signal both matter. These experiments do not establish what
an unrestricted decoder could extract from each model or a limitation
of JEPA in general.

### What the original six and twelve pairs got wrong

The original [six](jepa-readouts.md) and
[twelve](../../examples/plume-jepa/REPLICATION.md) pairs are separate
cohorts with different seeds and data. The original label *density*
referred to a route for estimating front strength. Here we checked
the predicted density itself too. Each entry shows **direct / JEPA**
on sharp cases. Lower relative error and higher spatial correlation
are better. Gain is the slope of prediction against truth across the
pixels of each future. A slope of one reproduces the true contrast
along that pattern.

| Pairs | Predicted quantity | Error (%) | Correlation | Gain |
| ---: | --- | ---: | ---: | ---: |
| 6 | Density itself | 25.54 / 30.18 | .961 / .943 | .991 / .913 |
| 6 | Front from density | 30.62 / 35.13 | .936 / .911 | .936 / .860 |
| 6 | Front learned directly | 57.51 / 54.93 | .754 / .763 | .527 / .603 |
| 12 | Density itself | 26.94 / 31.18 | .956 / .940 | .964 / .894 |
| 12 | Front from density | 30.54 / 35.48 | .935 / .912 | .898 / .825 |
| 12 | Front learned directly | 59.07 / 54.79 | .748 / .779 | .503 / .561 |

On twelve pairs JEPA's **+4.24 point** density error gap divides
into +0.49 from mean offset, +2.73 from contrast and +1.02 from
the remaining pattern. For the six pairs the corresponding numbers
were +0.57, +2.16 and +1.93. A uniform offset cancels when taking
the gradient. It cannot explain the front result.

For learned magnitude both predictions muted the true variations.
JEPA muted them less. In twelve pairs the **−4.28 point** gap divides
into −2.77 offset, −4.49 contrast and +2.98 residual. In six pairs
the corresponding numbers were −2.75, −7.13 and +7.30. Rounding affects
sums. Residual energy relative to truth was also higher for JEPA
(.151 vs .143 in twelve, .188 vs .152 in six). Stronger predictions
can have both higher correlation and larger absolute pattern errors.
The correlation advantage occurred in 10/12 and 4/6 pairs. These are
exploratory descriptions. A residual alone cannot diagnose misplaced
fronts. See [all field diagnostics](jepa-field-errors.csv).

### How the training data changed the result

The narrow initial plumes held **29.5%** as much material on average
as their wide counterparts. On sharp tests the gap between the two
readouts grew by **5.91 points** (paired 95% interval +2.36 to +9.45)
when width and amount changed together. Holding material at the
original amount left **+1.80 points** (−0.06 to +3.66). The primary
criterion failed. This leaves room for a geometry effect.

| Training shape | Starting amount | Front from density, direct / JEPA (%) | Learned front, direct / JEPA (%) | Change in gap (points) |
| --- | --- | ---: | ---: | ---: |
| Wide | Original | 30.54 / 35.48 | 59.07 / 54.79 | +9.21 |
| Narrow | Original | 25.57 / 30.85 | 58.44 / 52.71 | +11.01 |
| Wide | Reduced | 45.64 / 54.29 | 59.50 / 58.09 | +10.05 |
| Narrow | Reduced | 35.09 / 48.69 | 57.54 / 56.03 | +15.12 |

At fixed narrow geometry, restoring material improved JEPA's density
field error from 43.95% to 26.67% and direct training's from 31.55%
to 23.85%. The relative ranking survived all four conditions.

| Change in gap, points with paired 95% interval | Sharp | Ordinary |
| --- | ---: | ---: |
| Narrow shape at original amount | +1.80 [−0.06, +3.66] | +1.64 [+0.70, +2.58] |
| Narrow shape at reduced amount | +5.07 [+1.30, +8.84] | +5.42 [+1.49, +9.36] |
| Reduce amount at wide shape | +0.84 [−2.17, +3.84] | −4.31 [−6.84, −1.79] |
| Reduce amount at narrow shape | +4.11 [+0.34, +7.87] | −0.53 [−4.44, +3.38] |
| Difference between shape effects | +3.27 [−1.40, +7.94] | +3.78 [−0.62, +8.19] |
| Change both together | +5.91 [+2.36, +9.45] | +1.11 [−2.42, +4.64] |

The interaction interval spans zero. We cannot establish that
the amount effect depends on geometry or attribute a fixed fraction
to material. Rescaling also changed peak height and subsequent
diffusion. A useful next control would vary the scale seen by the
network while replaying identical simulated trajectories, then check
on fresh families and seeds. [Per-seed scores](jepa-material.csv)
use fractions of one, with geometry before amount in the labels.

## W29 protocol

In the [width study](https://github.com/MrScripty/Tuldok/pull/419)
the simulator normalized each initial scene to unit peak density.
Halving the plume widths changed total density too. Separate the two
variables by crossing training geometry (wide or narrow), material
amount (the sum from the wide or narrow version of that family) and
training objective (direct or JEPA). For the two new combinations
rescale the initial field uniformly to its assigned total and simulate
again. Keep centers, random draws and all commands fixed. Uniform
rescaling changes peak amplitude. Diffusion depends on density.
Matching the initial total does not control every spatial statistic.

Use twelve independent seed blocks of eight fits, the prior 96 training
families, 32 ordinary calibration families and 64 paired test families
on each of two test widths. Keep initialization, window streams,
schedules, matched convolution work and both linear readouts as in
the width study. Hide CUDA and use one CPU thread per command with
at most four fits or evaluations together. Use disjoint quick IDs
and two seeds only to check wiring. No tuning, pooling of replays or
optional stopping. The known test cases support mechanism checks only.

For each seed and training condition measure front strength on sharp
tests. Take JEPA minus direct relative L2 error for the density route
minus that gap learning magnitude directly. Average both futures within
each family and then families equally. The primary contrast is the
change with narrow geometry **at the wide family's original total**.
Require an increase above one percentage point and a two-sided paired
95% t interval above zero to say the effect persists. Assume independent
roughly normal seed differences conditional on these panels. Report
the change in material at each geometry, the width change at the other
amount and the interaction. Treat these and ordinary tests as descriptive.
Avoid inferring equivalence from an interval that includes zero.

Check the generated fields and commands, mass conservation within
1e-6 relative tolerance, split isolation, schedules and sampled draws.
Require the 48 unchanged controls to reproduce prior tensors and
scores. Rebuild the new combinations from clean storage. Verify all
forecasts and scores with a separate ridge solve to 1e-9 and check
the contrasts against the raw observations. Keep every result and
identify workflow gaps. The project uses separate example scripts
and study evidence. No changes to the original studies are needed.

## Exploratory check on the original pairs

The primary interval included zero. The original comparisons scored
front strength even on the route called density. Also examine the
density field itself and ask where the difference arises. Use the
six original pairs and the twelve replication pairs separately, then
the four training conditions. Freeze every model and probe.

For each future split each error field into a constant offset, a
multiple of centered truth and an orthogonal spatial residual.
Divide each component's squared norm by the product of the total
error norm and the true field norm. These shares add back to the
original relative L2 error. Give all components zero for perfect
prediction. Verify additivity, both saved front predictions and
reproducibility on the duplicate products. Report means for both
test panels. This is a diagnostic using labels, with no retraining
or corrections to the predictions. It cannot identify a cause of
the residual or a direction of miscalibration.

For the sharp cases both cohorts showed a smaller contribution from
offset and contrast and a larger one from the residual for learned
magnitude. The allocation depends on total error. Cross-check with
mean spatial Pearson correlation per future, independent of shift
and positive scale, and the signed slope of prediction on centered
truth (ideal 1). Check residual energy normalized only by truth
energy. These post hoc measures are descriptive.

## Reproduction and checks on December 28, 2026

Use the [replication environment](../../examples/plume-jepa/REPLICATION.md)
with PostgreSQL, a fresh Tuldok home and CPU PyTorch. Choose a new
directory for `root`. Inspect the plan before accepting the build.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python examples/plume-jepa/prepare_material.py "$root"
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Cross training geometry, material and objective'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/test
python -m tuldok_project build "$root/project" benchmarks/test --evaluation-jobs 4
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python examples/plume-jepa/verify_material.py "$root-outputs" > "$root-report.json"
python examples/plume-jepa/field_errors.py "$root-outputs" > "$root-fields.csv"
```

The primary estimate is `sharp.geometry_at_wide`. Pass `--previous`
with a W28 export and `--replay` with a fresh export containing the
two new conditions to verify weights and scores. Run field_errors.py
also on the six-pair export. The diagnostic CSV combines those rows
(unprefixed subjects) with W29 (geometry and amount prefixes).
Columns total through residual are fractions. Energy is residual
squared norm divided by squared truth norm, averaged over futures.

Protocol ddec0ddd preceded the study. The dataset exceeded its 0.25 GB
disk allowance before training. We raised it to 0.35 GB and retained
the failed run. The successful project 3ebe1ff took 288.47 s and the
clean replay of the new conditions e12457b took 167.47 s with
Python 3.12.3 and PyTorch 2.14.0+cpu. Both used
[parallel CPU recipes](https://github.com/MrScripty/Tuldok/pull/420)
at 290be4a0 with the additional build flag `--recipe-jobs 4`.
All 193 and 97 scheduled runs succeeded respectively. Replanning
scheduled zero work.

The 48 control fits matched W28 and 48 new fits matched their replay
exactly in saved tensors and scores. An independent ridge solve checked
73,728 measurements at 1e-9 absolute and relative tolerance. It shares
the forward pass. Field checks a5ba9875 and cf249454 followed the
primary result. All 648 diagnostic rows matched on replay. The
[three-factor report](https://github.com/MrScripty/Tuldok/pull/421)
at 5f6b5aeb recovered the planned contrast as `first_second_at_before`
with the following order. We checked all 312 seed contrasts on
sharp_change and ordinary_change against raw scores. Both projects
retain their own scripts and can be run without either CLI extension.

```bash
tu factorial "$root/project" test sharp_change --factor objective direct jepa \
    --factor geometry wide narrow --factor amount wide narrow
```

The private jepa-material-2026-12-28 archive contains project bundles,
source, outputs, diagnostics, verification scripts and a seed viewer.
