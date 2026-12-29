# W46 · Does material quantity change the benefit of empty-frame subtraction?

In [W45](https://github.com/MrScripty/Tuldok/pull/454) subtraction
improved whole-field steering response error in all 18 direct fits
on sharp scenes and in only three on ordinary scenes. Width changes
geometry and amount together. Cross the two at the **observed frame**
before rolling out. Unlike the [training study](../../research/jepa-material.md),
no weights or calibration data change.

## Before running

Freeze all original W17 and W19 network and density readout weights.
Use 128 new families at 83000000 with both original shapes and
commands. Repeat on the W45 panel at 82000000 for comparison only.
Check initial fields against training and calibration. Verify identical
commands between shapes and histories within each pair of futures.
Use double precision to simulate to step 8. For each family preserve
the two spatial profiles at this step. For each profile set its total
to the sharp or ordinary total by a single positive multiplier. Keep
the native cells exactly. Require the ordinary total to exceed the sharp
total in every case. Record the range of rescaling and peak densities.
Recompute both step 16 futures with the actual nonlinear dynamics.
Keep float32 inputs and labels as before. Reuse the same response to
zero input with identical commands for all four cells.

P, Z and T are the predicted, empty-input and simulated half differences
between the two futures. Measure subtraction benefit as squared norm of
P − T less squared norm of P − T − Z. Positive means improvement.
Normalize using both (a) the same family's **ordinary native** average
target energy for all four cells and (b) each cell's own average target
energy as in W45. For (a), the empty-response cost is identical in
all cells. Differences in benefit depend only on twice the inner product
of P − T with Z. Report the contribution of prediction and simulation
to this change. Also report original and corrected errors.

The primary endpoint uses direct models, fresh families and the common
denominator. Test whether the native sharp benefit exceeds native
ordinary and reducing amount at each fixed shape increases benefit.
Require all three paired lower endpoints above zero in each cohort.
To claim a change from harm to benefit on the ordinary shape, separately
require a negative upper endpoint at high amount and positive lower
endpoint at low amount in both cohorts. Report the two fixed-amount
shape contrasts, interaction, JEPA, earlier panel and both denominators
even on failure. Use paired family differences averaged equally within
seed, then two-sided 95% paired t intervals across the six and twelve
seeds separately. Assume independent approximately normal contrasts
conditional on this panel. Do not count scenes, widths or duplicate
builds as independent training replicates. Scaling a concentrated
profile up may put inputs outside training. This test concerns frozen
model behavior, not a causal explanation of training or JEPA in general.

Verify native scores against the W45 export. Recompute all contrasts
and cell scores independently within 1e-8 absolute and relative tolerance.
Build two clean projects with their original W45 histories, check
byte-identical results and preserved prior run IDs. No GPU. One CPU
thread per step with 0.2 wall hours and 0.1 GB outputs. Save both
projects, protocol and negative findings.
