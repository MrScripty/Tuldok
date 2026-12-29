# Can observed mass recover density contrast in a frozen JEPA model?

## What worked and what failed

**Scaling improved density error on sharp plumes but failed to recover
contrast.** On twelve fresh JEPA fits the mean error fell from 31.53%
to 30.01%. The paired change was **−1.527 percentage points** (95%
interval −3.041 to −0.014). Eight of twelve improved. The test just
cleared the predeclared threshold. The interval allows a very small
benefit and conditions on these particular families.

Both the model input and the readout targets had to move together
for this to help. Each entry is **JEPA / direct** relative error in
percent on the same examples. Every row uses identical trained
backbones within each objective and seed. Only readout calibration
and inference change.

| Scale applied | Sharp density | Sharp front from density | Sharp front learned directly | Ordinary density |
| --- | ---: | ---: | ---: | ---: |
| Neither | 31.53 / 27.32 | 35.71 / 30.76 | 54.19 / 57.76 | 16.92 / 13.98 |
| Input | 185.68 / 199.48 | 187.22 / 189.85 | 134.25 / 111.48 | 28.44 / 26.97 |
| Target | 70.29 / 71.00 | 70.60 / 72.77 | 78.00 / 78.56 | 28.55 / 26.42 |
| Both | 30.01 / 24.91 | 39.47 / 32.08 | 51.36 / 57.31 | 17.17 / 14.11 |

Relative error can exceed 100%. With input scaling alone the model
sees a common mass and has to recover the original absolute density
without receiving the scale explicitly. Scaling targets alone asks the
probe for a common mass from unscaled features. Neither partial control
worked on this shifted distribution. Direct training also benefited
from the complete intervention on sharp density (−2.42 points).
The difference between the two changes was +0.89 points (−1.15 to
+2.93). The experiment does not establish a JEPA-specific advantage.

### Why a better density score hid worse fronts

The total change for JEPA on sharp density splits into **−1.18 points
from offset, +2.20 from contrast and −2.55 from the residual**. Within
each future, project the error onto a constant, centered truth and the
orthogonal remainder. Divide each squared component norm by the product
of error norm and truth norm. This allocates the original L2 error in
proportion to error energy. A perfect prediction contributes zero.

A separate contrast check found the average slope of predicted
density against the true field fell from 0.900 to 0.874 (ideal 1).
A uniform offset cancels when taking spatial differences. The front
calculated from density got worse in 11 of 12 JEPA fits, by 3.76
points on average. A probe trained on front strength itself improved
by 2.84 points. On ordinary cases both density and directly learned
front strength worsened on average. These comparisons are descriptive.
See [per-model measurements](jepa-scale.csv), in fractions of one.

### What if we correct only physically impossible predictions?

On the same sharp panel we used the observed amount of material to
correct predictions. A uniform shift was enough to fix the mean.
It also made more pixels negative. Enforcing nonnegativity as well
improved the density score and preserved more of the front accuracy.
These post hoc results use the same labels for scoring as the primary
experiment. The corrections use only the observed input and prediction.

| JEPA density route | Field error | Derived front error | Negative pixels |
| --- | ---: | ---: | ---: |
| Original | 31.53% | 35.71% | 15.16% |
| Original with mean corrected | 30.73% | 35.71% | 24.40% |
| Original with both constraints | 29.64% | 35.09% | 0% |
| Scaled | 30.01% | 39.47% | 15.79% |
| Scaled with mean corrected | 29.81% | 39.47% | 22.23% |
| Scaled with both constraints | 29.53% | 39.13% | 0% |

With both constraints, the difference between scaled and original
density error shrank to 0.11 points. A held-out experiment should
compare both constraints on the original output against raw and scaled
predictions, with a front-accuracy guardrail. Conservation is known
in this simulator and can fail with sources or sinks. In the
[correction data](jepa-projection.csv) the subject prefix describes
scaling, while the correction column selects the physical constraint.

## W31 protocol

The [earlier study](https://github.com/MrScripty/Tuldok/pull/422)
changed the initial material and therefore the simulation. Direct
training recovered more density contrast. Here keep each simulation
and trained model fixed. Let s = 64 divided by the sum of densities
in the available frame at step 8. The constant 64 is a fixed choice
in ordinary plume units. No statistics from the future enter s.

Compare four ridge readouts on the same frozen prediction network.

* Raw uses the original frame and original calibration targets.
* Input multiplies the observed frame by s before prediction.
* Target multiplies calibration targets by each example's s and
  divides the predicted field by the observed s at inference.
* Both applies the input and target transformations together.

Use the replication architecture, loss, regularization and CPU work
schedule for JEPA and direct density training. Refit the readout in
each condition. Keep commanded velocities unchanged. Density-dependent
diffusion means exact scale equivariance is not guaranteed. Avoid
selecting a winner or tuning the scale on the test results.

Use 12 paired seeds 1201, 1213, 1217, 1223, 1229, 1231, 1237, 1249,
1259, 1277, 1279, 1283. Use fresh simulator families starting at
41000000 (96 train), 42000000 (32 calibration) and 43000000 (64 test).
Test both widths with identical commands. Keep both futures together.
Use disjoint quick data starting at 44000000 with seeds 1291 and 1297.
Use at most four simultaneous CPU fits or evaluations, each with one
thread and hidden CUDA. Rebuild from empty storage. Check exact tensor
and score equality. Independently reconstruct predictions with a second
ridge solve using the same frozen forward pass and check each score
to 1e-9 absolute and relative tolerance.

Primary outcome is **JEPA sharp density error, both minus raw**.
Require a decrease greater than one percentage point with the upper
endpoint of a two-sided 95% paired t interval below zero. Use relative
L2 per future, average futures within family and families within seed.
Assume independent roughly normal seed changes conditional on these
panels. Repeat on direct training and report the two partial controls,
the JEPA minus direct change, ordinary cases, learned front strength,
front strength derived from density and the additive offset, contrast
and residual contributions as descriptive checks. Do not count replay
as additional seeds. Report a failed criterion and any regression.

## Frozen follow-up protocol

The primary estimate was −1.53 points, but the contrast contribution
increased and the front error calculated from density rose. Check how
much of the density benefit survives correcting the mean alone. Use
the frozen raw and both outputs from each arm. Add the mean of the
observed frame minus the mean of the predicted frame to every predicted
pixel. This signed correction leaves spatial differences intact and
can produce negative densities. Also test the closest nonnegative
field with the observed sum by Euclidean projection onto the simplex.
This can change gradients. Neither correction sees the future.

Use both panels. Report relative L2 for density and derived front,
signed gain of prediction on true density, and fractions of negative
pixels before and after. Verify mean conservation, the constrained
optimum against an independent bisection solution, unchanged gradients
for mean correction, and the replay. Keep results exploratory.
These are interventions on a fixed simulator with known conservation.
They cannot establish a general gain from normalization.

## Reproduce the study

Use the [replication CPU environment](../../examples/plume-jepa/REPLICATION.md)
with a fresh project directory, Tuldok home and PostgreSQL database.
Set `root` to a new directory path. Add `--quick` to both preparation
and verification for the separate two-seed wiring check.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example=examples/plume-jepa
python "$example/prepare_scale.py" "$root"
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Test observed mass on frozen plume predictions'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/test
python -m tuldok_project build "$root/project" benchmarks/test --evaluation-jobs 4
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python "$example/verify_scale.py" "$root-outputs" > "$root-verified.json"
python "$example/scale_projection.py" "$root-outputs" > "$root-projection.csv"
tu uncertainty "$root/project" sharp_field --unit within-fit --interval-method paired-t \
    --pair-seeds test raw-jepa- both-jepa-
```

Give `verify_scale.py` a second complete export with `--replay` to
compare weights and scores. To inspect the decomposition with the
paired report at a1ef1bf4 append `--component sharp_field_offset
--component sharp_field_contrast --component sharp_field_residual`.

## Evidence on December 28, 2026

The primary protocol 4ce1c47f preceded the build at 4e89df4a. We
ran projects 8f8e7f9 and beed641 in independent stores with Python
3.12.3 and PyTorch 2.14.0+cpu. Both used the CLI at 290be4a0 with
the additional build flag `--recipe-jobs 4`. All 121 runs per store
succeeded in 149.66 and 158.14 seconds respectively. Planning again
scheduled zero work. The quick project completed 21 runs.

All 96 readout states and 294,912 measurements matched exactly on
replay. The offline calculation used NumPy least squares and a separate
error projection, sharing the simulation and frozen forward pass.
The 24 Tuldok comparisons matched the raw results for every seed and
all 96 intervals to 1e-9. Checking the breakdown started no new runs.

Follow-up d26589c7 preceded the corrections. An independent bisection
solver checked every constrained field. All 288 summary rows were
identical on replay. The private jepa-scale-2026-12-28 archive retains
the project bundles, code, outputs, reports and verification scripts.
