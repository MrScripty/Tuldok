# W40 · Are the plume forecasts in the wrong place?

W33 measured a gap in centered density error even after correcting
physical violations. A shift of a periodic image changes the phase of
its Fourier coefficients while preserving their magnitudes. Does phase
account for most of the extra spatial error in our JEPA forecasts?

## Protocol before opening outcomes

Use the W33 project at c70e040a. Keep all 12 pairs of JEPA and direct
models and their original linear density readouts frozen. Use fresh
families 72000000 through 72000063, both widths and both commands.
Predict step 16 from step 8. Require identical commands between widths
and disjoint initial fields from W33 training, calibration and testing.
Reusing fitted seeds means this is conditional on the earlier models.

Use the full orthonormal discrete Fourier transform in two dimensions.
Keep the squared error at zero frequency as a separate mean term. For
each other coefficient pair p and y, the squared magnitude discrepancy
is (|p|−|y|)². Phase contributes 2(|p||y|−Re(p conjugate(y))).
Their sum is |p−y|² even at zero amplitude. Divide summed contributions
by total true field energy including the mean. Report squared relative
errors. Validate against pixel errors and an independent transform.

The primary contrast is raw JEPA minus raw direct on sharp fields.
Average commands within family then families within each fitted seed.
Require positive lower endpoints on two-sided 95% paired t intervals
for both centered error and phase contribution minus magnitude
contribution. This tests whether phase accounts for more than half
of a positive centered gap. Use equal weights across 12 seeds,
assuming independent approximately normal paired differences on a
fixed panel. Keep missed conditions and seed reversals. Compare
ordinary plumes and joint nonnegative mass projection descriptively.

Phase includes far more than a common displacement. This measurement
cannot by itself demonstrate misregistration, locate the source of an
error in the network or estimate performance on unrelated simulations.
Keep subsequent interventions separate from the primary question.
Replay in a fresh CPU project using W33's independently rebuilt weights.
Retain results and the version of this note present at each build.
