# Do physical constraints improve density without damaging fronts?

Follow-up study · [Can moving each forecast correct the density error?](jepa-spatial-phase.md)

## What we learned about JEPA

**The readout explains why the winner can flip. The density gap
survives a correction for physically impossible outputs.** In this
plume simulator both models can estimate the strength of a front,
the magnitude of the spatial gradient of density. The answer depends
on what information and calculation we give the last layer.

In the [six pairs](jepa-readouts.md) and
[twelve new pairs](../../examples/plume-jepa/REPLICATION.md), the
column called density scored **front strength calculated from
predicted density**. JEPA had less error on average when a single
location had to predict strength directly. The model trained on
density did better when we computed differences between neighbors.
The switch toward direct training occurred in every pair. The two
counts refer to independent training seeds in separate studies.
They say nothing about how changing batch size affects performance.

Three interventions help separate possible explanations.

* [Change spatial access](jepa-spatial-access.md) while keeping the
  features, cases and labels fixed. On twelve pairs, estimating the
  signed gradient components at one location gave 44.27% front error
  for JEPA and 66.08% for direct training. Giving the readout aligned
  neighbor differences gave 35.53% and 30.41%. Crossing axes lost the
  benefit. Local access favors JEPA here.
* [Change the loss](https://github.com/MrScripty/Tuldok/blob/977325b5/docs/research/jepa-density-loss.md)
  with the same architecture, initial weights, updates and data.
  Direct supervision improved density itself on six of eight seeds
  but hurt front estimates from local components on all eight.
* [Control the amount of material](https://github.com/MrScripty/Tuldok/blob/d03da42f/docs/research/jepa-material.md)
  when narrowing the training plumes. The narrower plumes originally
  carried only 29.5% as much material. Restoring it reduced JEPA's
  density error from 43.95% to 26.67%. Direct error also fell, from
  31.55% to 23.85%. The ordering persisted.

The earlier field diagnostics found weaker reproduction of density
contrast by JEPA. Its directly learned front strengths were less
muted than those from direct training. A uniform bias in predicted
density cancels when taking differences. We can test how far correcting
the total and preventing negative densities takes us on fresh data.

## Fresh sharp plumes

Mean relative errors in percent across 12 new paired seeds. Lower
is better. Front here uses the density estimate and the known
gradient calculation. See [all seed means](jepa-conservation.csv).

| Readout | JEPA density | JEPA front | Direct density | Direct front |
| --- | ---: | ---: | ---: | ---: |
| Raw | 30.40 | 35.06 | 27.12 | 30.87 |
| Shift total | 29.71 | 35.06 | 26.58 | 30.87 |
| Clip negatives | 30.00 | 34.72 | 26.48 | 30.35 |
| Both constraints jointly | 28.93 | 34.59 | 24.93 | 30.19 |
| Scale to 64 and back | 29.16 | 38.83 | 24.20 | 31.00 |

The separate learned magnitude estimate stayed at 55.89% for JEPA
and 60.82% for direct training. Both methods did much better with
the gradient calculation.

**The primary test missed its required gain.** For JEPA the joint
correction improved both outcomes on all 12 seeds. Density changed
by −1.478 points (95% paired t interval −1.983 to −0.972). The
upper endpoint missed the −1.000 threshold by 0.028 points. Front
error changed by −0.468 points (−0.652 to −0.285), meeting the
limit of +0.500. On ordinary plumes the same correction moved JEPA
density from 16.53% to 16.15% and front error from 25.26% to 25.22%.

Projection onto the feasible set cannot increase Euclidean distance
to a feasible truth. The size of the gain and the front response are
empirical questions. The uniform shift leaves gradients unchanged
up to roundoff. It increased negative pixels from 13.26% to 21.40%
for JEPA. Clipping alone raised absolute mass error from 12.15% to
13.12%. Joint projection removed both violations to numerical precision.
The average squared relative error in the centered field still measured
0.09024 for JEPA and 0.06754 for direct training. The remaining gap
concerns spatial variation. This does not identify which internal
operation produced it or what a more flexible decoder could recover.

## A false sense of physical accuracy

When an unseen sink removed 25% of the material, joint correction
improved JEPA density from 46.42% to 42.00% and fronts from 46.86%
to 45.73%. Both numerical criteria would pass in this exploratory
comparison. Yet the predicted total was **33.33% too high**. Keeping
the old total predicts 1/0.75 times the new one.

Why did the scores improve? The raw model overpredicted total mass
by 45.89% on average. Correcting to the old amount reduced this bias.
The uniform contribution to mean squared relative error fell from
0.04630 to 0.02254. The centered contribution fell from 0.18164 to
0.16308. These terms add before taking square roots. See the
[physical checks](jepa-physics.csv) in fractional units. A lower
forecast error alone cannot validate a conservation assumption.


## W33 protocol

A [post hoc check](https://github.com/MrScripty/Tuldok/pull/423)
suggested a density estimate can be corrected after prediction.
On entirely fresh simulation families compare these alternatives
on the same frozen JEPA and direct density models.

* Raw uses the original affine density readout.
* Positive replaces negative densities with zero.
* Mass shifts each field by a constant to restore the observed total.
* Joint finds the closest nonnegative grid with the observed total.
* Scaled uses the earlier input and target transformation with a
  fixed mass of 64, refitting the readout on calibration families.

Corrections receive the predicted field and the observed frame at
step 8. Only scoring sees the true field at step 16. Compute front
strength from the corrected densities in every condition. Also score
the unmodified linear front readout for context. No retraining for
any change of correction.

Predeclare a single joint decision for joint versus raw JEPA on
sharp plumes. The **upper endpoint** of the paired 95% t interval
must be below −0.010 for the relative density error difference and
below +0.005 for the relative front-strength error difference.
The first requires evidence of more than one percentage point of
improvement. The second allows less than half a point of loss, a
study choice in the same units. Strict inequalities. Require both.
Use candidate minus baseline, per-future relative L2, two futures
averaged per family, equal family weights and one paired change
per independent seed. Assume roughly normal seed changes on the
fixed panel. Do not use the 128 futures as independent replicates.

Report other comparisons descriptively, including the incremental
effect over clipping. Check ordinary plumes and a deliberate failure
of conservation. For the latter score sharp predictions against a
second scenario with a uniform 25% removal immediately before the
last measurement. The external sink is not observable by the model.
It tests sensitivity to a broken assumption. It is paired with the
original sharp panel and supplies no additional independent families.

Use the [replication schedule](../../examples/plume-jepa/REPLICATION.md)
with the same initialization and window draws within each seed.
Use 12 seeds 1601, 1607, 1609, 1613, 1619, 1621, 1627, 1637, 1657,
1663, 1667, 1669. Start 96 training, 32 calibration and 64 test families
at 51000000, 52000000 and 53000000. Use separate quick seeds 1693
and 1697 and families starting at 54000000. No tuning or selection
on these results. Hide CUDA, one thread per command and at most four
concurrent CPU recipes or evaluations. Rebuild in independent storage.
Require identical replay tensors and observations. Recreate forecasts
with a separate ridge solve and constrained optimizer using the same
forward pass. Check every result to 1e-9 absolute and relative
tolerance. Keep the projects, all controls and negative findings.

## Why did reported error fall even with an external sink?

The sharp primary comparison missed its density margin. On the sink
control the relative error still improved after projection, despite
the incorrect conservation assumption. Check mean absolute and signed
relative mass error against the available target, plus the percentage
of negative pixels in each saved field. Decompose the **squared**
relative density error into a spatially uniform mean contribution
and a centered spatial remainder for each future. Check closure per
reading. Report this exploratory diagnostic on all predictions. No
change to the predeclared metric or its acceptance threshold.

## Reproduction and checks on December 28, 2026

Start with the [CPU environment](../../examples/plume-jepa/REPLICATION.md),
an empty Tuldok home and database. Set `root` to a new directory path.
Use `--quick` on preparation and verification for a separate wiring check.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example=examples/plume-jepa
python "$example/prepare_constraints.py" "$root"
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Compare physical constraints'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/test
python -m tuldok_project build "$root/project" benchmarks/test --evaluation-jobs 4
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python "$example/verify_constraints.py" "$root-outputs" > "$root-verified.json"
python "$example/check_physics.py" "$root-outputs" > "$root-physics.csv"
```

To add six physical diagnostics without retraining, run the following.

```bash
python "$example/add_physics.py" "$root"
git -C "$root" add code project
git -C "$root" commit -m 'Check total mass and negative pixels'
python -m tuldok_project plan "$root/project" benchmarks/test
python -m tuldok_project build "$root/project" benchmarks/test --evaluation-jobs 4
python -m tuldok_project products "$root/project" --save-to "$root-extended"
python "$example/verify_constraints.py" "$root-extended" --physics > "$root-checked.json"
```

Give the verifier a second matching export via `--replay`. To check
the primary decision on the full project with [paired margins](https://github.com/MrScripty/Tuldok/pull/425)
use this command. Expect exit status 3 because the gain missed.

```bash
tu uncertainty "$root/project" sharp_density --unit within-fit \
    --pair-seeds test raw-jepa- joint-jepa- --tradeoff sharp_front \
    --interval-method paired-t --require-margins 0.010 0.005
```

Protocol db197d39 preceded the 25-run quick build. For the full
study d699002a separated evaluation and training sources. Projects
c70e040 and 22e6094 used Python 3.12.3 and PyTorch 2.14.0+cpu. The
initial builds used Tuldok 290be4a0 and added `--recipe-jobs 4`.
Each completed 145 runs in 149.13 and 154.93 seconds respectively.
All 24 fitted states and 138,240 observations matched exactly on replay.
The offline check shares the simulator and forward pass and uses
NumPy least squares and bisection for an independent reconstruction.

Follow-up protocol 1c1a8754 preceded the physical diagnostics.
Adding the evaluator at 7d59cb3c ran 120 evaluations per store in
88.29 and 98.21 seconds. All 25 input product records stayed identical
in each store, including run IDs and hashes. The exported fields and
original observations stayed identical. We checked all 230,400 readings
per store, including the new physical measures, and verified exact
score replay. The 42 paired reports agreed with separate calculations
on the original products. Only one comparison was primary.
