# W72 · Can changing plume width explain a change of winner?

In [W70](https://github.com/MrScripty/Tuldok/pull/615) two of 64
ordinary families never showed the panel ranking in any six of
twelve fit pairs. In [W71](https://github.com/MrScripty/Tuldok/pull/617)
rotations and reflections preserved those exceptions. Halving width
restored the panel ranking on both. Changing width also affects the
amount of material. Which intervention restores the pattern?

## Before observing new scores

Keep all 24 W19 models and both fitted readouts fixed. Keep both
commands for each family. Use all original 64 families for exploration
and endpoint agreement with the untransformed W71 results. Separately
test 256 new families starting at 183000000. Never add families to
reach a target count. Scale every Gaussian width before normalization
by 0.5, 0.625, 0.75, 0.875, 1, 1.125 and 1.25 while preserving centers,
strength draws and velocity fields. Forecast from step 8 to step 16.

For each family define a reversal by two strict inequalities. Mean
relative error for gradient magnitude is lower with JEPA when learned
directly and lower with direct training when derived from predicted
density. Compare on the same true gradient. Average both commands
before averaging paired fits. Count each of the 924 six-pair subsets.
These overlapping subsets describe sensitivity and are not replicates.

1. Select fresh families with zero reversals in the 924 ordinary
   subsets. Require at least four, otherwise call the test inconclusive.
   Predict that more than half show a reversal at half width across
   all twelve pairs. Also report the result on each command, and
   whether subset support increases monotonically from 1 to 0.5.
2. On those same families use the [W46](w46-material-response.md)
   intervention at the observed frame. Scale ordinary density down
   to sharp mass without changing proportions. Compare this with the
   original sharp field at that same mass. Predict more reversals for
   the sharp shape than for lowering ordinary mass alone. Also check
   sharp shape at ordinary mass as a sensitivity control. Report peaks
   outside the original observed range. Recompute the nonlinear future
   for every intervention. Do not attribute shape effects solely to
   spatial frequency, amplitude or training.
3. Show the full unselected panels, individual commands and both
   routes. Count families once. Distinguish the two selected original
   cases from the fresh test. Report misses and ties.

Run on CPU with CUDA hidden, one math thread, 4 GiB and no swap.
Verify disjoint inputs, exact commands and endpoint agreement, retain
every score, check each family count independently, repeat from a
clean bundle and independent inventories, and restore the study with
no scheduled build. Treat this as a simulator intervention on frozen
models. It cannot identify a general JEPA weakness.
