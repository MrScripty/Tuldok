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
