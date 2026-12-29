# W40 second follow-up · Is the displacement a fixed bias?

The first oracle narrowed the sharp raw gap by .012321, or 61% in
the mean, but the majority test missed. Can a constant shift per
fitted model recover that difference without using future answers?

Freeze one displacement per seed, model, width and readout on 64
new calibration families beginning at 74000000. Minimize the mean
normalized squared error over the same 96 by 96 periodic grid as
before. Give both commands equal weight. Keep the same frequency
exclusions. Apply it unchanged to the next 64 families starting at
75000000. Recompute unshifted and oracle errors on this test panel.

For raw sharp forecasts, compare mean gap reductions (JEPA minus
direct before alignment, minus that difference after alignment).
Require a positive lower 95% endpoint for oracle reduction. Examine
twice the fixed reduction minus the oracle reduction. A negative
upper endpoint supports recovering less than half. A positive lower
endpoint supports recovering more than half. Use the same two-sided
paired t intervals and fixed-panel assumptions. Report how many
selected shifts were zero, the separate arm means and all seeds.
This exploratory control cannot rule out an input-dependent bias
or displacements smaller than the grid spacing.
