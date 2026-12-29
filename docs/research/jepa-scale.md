# Can observed mass recover density contrast in a frozen JEPA model?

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
