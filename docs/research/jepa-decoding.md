# How much density can we recover from frozen plume features?

## W35 protocol

The direct model had lower mean density error with an affine probe.
Is that advantage sensitive to nonlinear access to the same features?
Do we see a different result immediately before the last normalization?

Freeze the [six pairs](jepa-readouts.md), the [twelve-pair replication](../../examples/plume-jepa/REPLICATION.md)
and the twelve [constraint study](https://github.com/MrScripty/Tuldok/pull/426)
pairs. Keep cohorts separate. Use the last cohort as primary.
No model updates, additional inputs or neighborhood access. At each
location use the same 16 features before or after the final layer
normalization. Verify the post-normalization activations against the
original forward pass. Compare affine ridge with ridge on all linear
and unique quadratic terms. Keep raw feature units, a free intercept,
penalty 0.01 on every other coefficient and the same labels. Increasing
capacity also changes the effective regularization.

Use fresh ordinary calibration scenes 57000000–57000031 and test
scenes 58000000–58000063. Test both ordinary and half-width sharp
plumes with identical commands. Keep both futures together. Evaluate
at step 16 from step 8. Score relative L2 for density and for the
gradient magnitude calculated from that density. Average futures
within family and families within seed. Check whether each model
beats the same prediction scored against the opposite future. This
control asks whether the predictions distinguish the commands.

Primary contrast on sharp density after normalization is the change
in JEPA minus direct error when replacing affine with quadratic.
Require the upper endpoint of a two-sided 95% paired t interval below
−0.01 (gap narrows by more than one percentage point). Use all twelve
matched seeds with equal weight, assuming approximately normal
independent seed differences conditional on this panel. Report both
arms and the residual gap. A smaller gap caused by degrading direct
training alone is not evidence of improved JEPA decoding. All other
comparisons are descriptive. No tuning, selection or pooling.

Use one CPU thread and hidden CUDA. Check all results against the
independent replay exports and an alternative ridge solve using
augmented least squares, retaining per-future values. Require exact
score replay and agreement within 1e-7 absolute and relative tolerance
between solvers. Verify source identities and preserve the fitted
decoders. Failure to recover density with this probe cannot establish
that the information was destroyed.

## Exploratory follow-up on command response

The quadratic readout helped both models without closing the gap.
Swapping the two true futures increased errors for both. Do the
remaining differences reflect what the two forecasts share, or
how they respond to different commands from exactly the same frame?

For each sharp family split the two field errors into their midpoint
and half-difference. Divide the squared norm of each by mean target
energy across the two futures. Their sum must equal total squared
error divided by total target energy. Unlike the primary metric,
this measure weights both futures by their energy within each family
and does not take the square root. Compare both contributions, plus
the predicted half-difference projected onto the true half-difference
(a gain of one recovers its amplitude along that direction). Report
the effect on each cohort separately using both final-layer probes.

Rebuild predictions from saved coefficients and the verified frozen
models. Check per-future scores against the first analysis and compare
the decomposition across independently built checkpoints. No further
training, selection, tuning or inferential claims.

## Intervention on a new panel

All three cohorts showed a weaker projection onto the true change
for JEPA. Raising amplitude may help when the change points in the
right direction. It may also amplify errors in the predicted pattern.
Test this on independent families with the fixed quadratic readout
after normalization. No further changes to the networks or probes.

For each model obtain one positive multiplier from the **predicted**
half-differences and true half-differences on 32 sharp calibration
families starting at 59000000. Minimize the sum of squared errors
weighted by inverse family target energy, using one common scalar
per model. Use zero if the optimum is negative. Freeze the multiplier
and apply to 64 sharp families starting at 60000000. Preserve the
predicted midpoint. Keep both forecasts in each family and never
consult test labels to choose the multiplier. This diagnostic needs
both possible commands from the same initial frame. It is not a
single-future forecasting method.

For the constraints cohort, require the upper endpoint of the paired
95% t interval for the change in JEPA minus direct relative density
error to be below −0.01. Report both arms, multipliers, before and
after gains, and squared error in the true change direction and
orthogonal to it. Treat the earlier cohorts as descriptive checks.
Compute relative L2 per future as above. Verify exact replay and
check fitted multipliers by a separate scalar least-squares solve.
