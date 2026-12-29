# Do physical constraints improve density without damaging fronts?

## W33 protocol

A [post hoc check](https://github.com/MrScripty/Tuldok/pull/423)
suggested a density estimate can be corrected after prediction.
On entirely fresh simulation families compare these alternatives
on the same frozen JEPA and direct density models.

* Raw uses the original affine density readout.
* Positive replaces negative densities with zero.
* Mass shifts each field by a constant to restore the observed total.
* Joint finds the closest nonnegative grid with the observed total.
* Scaled uses the earlier input and target transformation with a
  fixed mass of 64, refitting the readout on calibration families.

Corrections receive the predicted field and the observed frame at
step 8. Only scoring sees the true field at step 16. Compute front
strength from the corrected densities in every condition. Also score
the unmodified linear front readout for context. No retraining for
any change of correction.

Predeclare a single joint decision for joint versus raw JEPA on
sharp plumes. The **upper endpoint** of the paired 95% t interval
must be below −0.010 for the relative density error difference and
below +0.005 for the relative front-strength error difference.
The first requires evidence of more than one percentage point of
improvement. The second allows less than half a point of loss, a
study choice in the same units. Strict inequalities. Require both.
Use candidate minus baseline, per-future relative L2, two futures
averaged per family, equal family weights and one paired change
per independent seed. Assume roughly normal seed changes on the
fixed panel. Do not use the 128 futures as independent replicates.

Report other comparisons descriptively, including the incremental
effect over clipping. Check ordinary plumes and a deliberate failure
of conservation. For the latter score sharp predictions against a
second scenario with a uniform 25% removal immediately before the
last measurement. The external sink is not observable by the model.
It tests sensitivity to a broken assumption. It is paired with the
original sharp panel and supplies no additional independent families.

Use the [replication schedule](../../examples/plume-jepa/REPLICATION.md)
with the same initialization and window draws within each seed.
Use 12 seeds 1601, 1607, 1609, 1613, 1619, 1621, 1627, 1637, 1657,
1663, 1667, 1669. Start 96 training, 32 calibration and 64 test families
at 51000000, 52000000 and 53000000. Use separate quick seeds 1693
and 1697 and families starting at 54000000. No tuning or selection
on these results. Hide CUDA, one thread per command and at most four
concurrent CPU recipes or evaluations. Rebuild in independent storage.
Require identical replay tensors and observations. Recreate forecasts
with a separate ridge solve and constrained optimizer using the same
forward pass. Check every result to 1e-9 absolute and relative
tolerance. Keep the projects, all controls and negative findings.

## Why did reported error fall even with an external sink?

The sharp primary comparison missed its density margin. On the sink
control the relative error still improved after projection, despite
the incorrect conservation assumption. Check mean absolute and signed
relative mass error against the available target, plus the percentage
of negative pixels in each saved field. Decompose the **squared**
relative density error into a spatially uniform mean contribution
and a centered spatial remainder for each future. Check closure per
reading. Report this exploratory diagnostic on all predictions. No
change to the predeclared metric or its acceptance threshold.
