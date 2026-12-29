# Do narrower training plumes hurt density recovery because they contain less material?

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
