# Why did the plume ranking change?

## W23 diagnostic

This is a retrospective intervention on the six-pair and twelve-pair
studies. The original rankings and the later signed-gradient result
are known. Set these checks before fitting any additional probes.
Use only the stored models, ordinary calibration panels and held-out
ordinary and sharp panels. Do not pool cohorts or count replays as
new fits. Run on CPU with one numerical thread per process.

First reproduce the original predictions and score actual density
before the gradient calculation. Both published readout comparisons
scored the **magnitude** of the gradient of future density, including
the approach that predicted density as an intermediate step.

For each frozen feature map, fit two affine ridge regressions predicting
the signed horizontal and vertical components of the true gradient.
Always take the norm of the two outputs and score relative L2 error
against true magnitude. Use a free intercept and 0.01 ridge penalty.
Hold labels, estimator, channel count, family, commands and fitting
budget fixed. Change only the features supplied to each regression.

- Center uses the 16 channels at the prediction location.
- Aligned uses the centered difference of each channel along the
  matching axis. This supplies a spatial operation at the readout.
- Crossed uses the same operation along the other axis as a control.
- Neighbors supplies the center and all four adjacent cells to each
  regression. This costs five times as many slopes and lets the
  readout learn the spatial combination.

Check whether the JEPA minus direct gap changes sign from center to
aligned on sharp plumes. Count seed directions and show ordinary
plumes separately. Repeat the two matched-size probes with penalty
0.0001 and 1. These are sensitivity checks. Average the two futures
within each family and weight each family and seed equally. Compare
the new results to an independent solve and fresh copies of the same
saved outputs. Require original field agreement and agreement between
solvers within 1e-8 absolute and relative tolerance. Report failures.
No population inference or claims about untested architectures.

## Results on December 28, 2026

**The relative advantage depended on the spatial information supplied
to the readout.** Both models already use spatial convolutions. Center
access means the readout sees only one location in the predicted
feature map. It does not mean the model sees only one input pixel.

These are relative errors in percent on sharp plumes. Every row scores
the same front strength. Within each column pair the frozen networks,
calibration and test cases are identical across rows.

| Readout | Six direct | Six JEPA | Twelve direct | Twelve JEPA |
| --- | ---: | ---: | ---: | ---: |
| Original scalar magnitude | 57.51 | 54.93 | 59.07 | 54.79 |
| Original density then gradient | 30.62 | 35.13 | 30.54 | 35.48 |
| Signed components, center | 66.55 | 46.60 | 66.08 | 44.27 |
| Signed components, aligned differences | 30.42 | 35.08 | 30.41 | 35.53 |
| Signed components, crossed differences | 71.29 | 66.51 | 72.43 | 63.57 |
| Signed components, learned neighborhood | 29.23 | 33.83 | 29.40 | 34.21 |

Moving from center to aligned inputs shifted the gap toward direct
training in every pair at both widths. The winner changed on sharp
plumes in five of six and nine of twelve pairs. On ordinary plumes,
JEPA led at center by 19.61 and 21.17 points. Direct training led
with aligned differences by 4.30 and 5.32 points. The mean rankings
persisted at both alternative penalties. Crossing the axes kept
feature count and spatial distance fixed but harmed both methods.
A larger learned neighborhood also put direct training ahead.

The original density readout computes a weighted sum of channels
at each cell plus a constant. Subtracting two neighboring outputs
cancels that constant. This is exactly the same as applying the
weights to the difference between their feature vectors. The
aligned probe uses that spatial information but fits its own weights
for each axis directly on the signed targets. It recovered nearly
the same errors as the density route. A change in supervision to
density at readout time was unnecessary to flip the average ranking.

In a separate check scoring density itself, sharp-panel errors were
25.54% direct versus 30.18% JEPA for six pairs and 26.94% versus
31.18% for twelve. The direct model trained against future density.
JEPA trained against normalized teacher features. The probes show
which information is linearly accessible given a particular spatial
operation. They cannot identify the internal cause of the difference.
Teacher normalization, loss, architecture, data distribution and
optimization remain possible contributors. All results concern one
simulator and frozen models. The paired design does not establish a
general property of JEPA.

## Verification

Protocol 60fcd7ce preceded these probes. From the repository root with
the original CPU environment, set `six` and `twelve` to the two trusted
[original](https://github.com/MrScripty/Tuldok/pull/403) and
[replication](https://github.com/MrScripty/Tuldok/pull/405) product directories.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python examples/plume-jepa/spatial_access.py six "$six" --save-cases six.npz > six.json
python examples/plume-jepa/spatial_access.py twelve "$twelve" --save-cases twelve.npz > twelve.json
```

At 5b5c799a both cohorts reproduced their original fields and produced
identical summaries and individual errors from separate replay copies.
A second implementation using circular padding and augmented PyTorch
least squares agreed with the NumPy solver on 101,376 per-future scores
to within 1.75e-12 absolute error. Both share the frozen forward pass.
The private `jepa-spatial-access-2026-12-28` companion retains both
implementations, all paired results and the reproduction instructions.
