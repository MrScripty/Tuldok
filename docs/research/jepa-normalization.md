# Does normalizing each location cost JEPA information about density?

## W24 protocol

W23 showed that changing access to neighboring features could reverse
the ranking of frozen plume forecasts. Test a possible training cause.
Layer normalization currently removes the channel mean and scale at
each location. Instead compute those statistics once per frame across
all channels and positions, preserving local differences in those two
statistics. Both use epsilon 1e-5 with no learned affine parameters.

Cross the target encoder's final normalization (local or frame) with
the predictor's final normalization (local or frame). Leave the context
input normalization local in every run. Changing the teacher alone
might create a mismatch with the predictor. Compare both matched and
mismatched settings. This changes gradient dynamics as well as the
information retained. It cannot isolate those pathways or generalize
beyond this architecture and simulator.

Reuse the first eight W19 JEPA seeds (203, 211, 223, 227, 233, 239,
251, 263) and training set (96 families starting at 6000000).
Match initialization, all 687 batches of eight, optimizer, moving
average, FP32 CPU execution and estimated convolution work within seed.
Check the local/local weights against W19. Use new ordinary calibration
families 14000000 through 14000031 and test families 15000000 through
15000063, ordinary and half width with identical commands. Exclude
overlap by family and initial state. No tuning, exclusions or stopping
based on scores.

Freeze each predictor. Fit affine ridge probes (0.01 penalty, free
intercept) for density, gradient magnitude and the signed horizontal
and vertical gradients from one location. Also predict each signed
component from centered differences of features along that axis.
Score the norm for both signed probes. Record relative L2 errors per
future, averaging within family, then over families, then over seeds.

Primary question on sharp plumes: does moving the teacher to frame
normalization lower density error averaged equally over predictor
settings? Require a decrease exceeding one percentage point and a
two-sided 95% paired t interval excluding zero across eight seed
contrasts. Report the effect separately for each predictor and the
interaction (teacher effect under frame prediction minus teacher effect
under local prediction). If signs differ, avoid a uniform interpretation.
These and all remaining comparisons are descriptive. Intervals assume
independent, approximately normal seed contrasts given the fixed data.
Keep every run and report negative results.

Recompute probe fits and individual errors independently within 1e-8
absolute and relative tolerance. Check the intervention against a
separate normalization calculation and the baseline against archived
weights. Rebuild from a clean checkout and empty product store. Check
all learned tensors and forecasts. Replays add no seeds.

## Initial result and frozen follow-up protocol

The primary criterion failed. Changing the teacher increased mean
sharp density error by 0.24 percentage points (paired 95% interval
−0.67 to +1.16). With local prediction it changed by −0.44 points,
with frame prediction by +0.92. The estimated interaction was +1.36
points (−0.13 to +2.86). Neither a uniform teacher benefit nor a
reliable mismatch effect follows from these results.

Changing the predictor from local to frame raised sharp density error
by 5.74 points (descriptive interval +3.94 to +7.54). All eight
seed averages moved in that direction. This setting affects training
and the final representation a probe sees. Separate the two using
the frozen 32 models. After training, apply both final normalizations
to each predictor, refitting the density probe on exactly the same
calibration data each time. No changes to context, commands, weights
or test cases. Verify original scores within 1e-8. Compare training
settings with the same final transformation and compare transformations
on the same weights. Average equally over teachers and paired seeds.
Report both panels and individual seeds as exploratory findings.
