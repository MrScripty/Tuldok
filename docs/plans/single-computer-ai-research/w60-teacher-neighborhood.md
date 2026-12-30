# W60 · Does the teacher's spatial context explain the readout gaps?

## Decision recorded before training

The [spatial access comparison](../../research/jepa-spatial-access.md)
used the original six and twelve paired seeds. On sharp plumes JEPA
lost on density and won when local features predicted signed gradient
components. Test whether removing directional information from the
future patch during training erases most of the latter advantage.

Repeat both historical panels separately. Keep 96 training families,
32 ordinary calibration families, 64 test families, action sequences,
initialization, student, EMA update and sampled windows fixed within
each seed. Repeat direct density training (698 updates) and ordinary
JEPA (687). Fit two more JEPA models from scratch at 687 updates.

* **Radial** averages each first teacher kernel over the four quarter
  turns. This preserves the center, the sum of the axial weights and
  the sum of the diagonal weights. A patch and its quarter turn then
  have the same representation up to floating point error.
* **Center** puts the sum of all nine weights on the central cell.
  The teacher loses even symmetric neighborhood information.

Keep periodic dense convolutions and their declared MAC budget.
Projection arithmetic is outside that budget. Both preserve constant
field response for a fixed teacher but can change signal variance,
frequency response and the subsequent student and teacher trajectory.
An effect would implicate this intervention in this simulator. It
cannot prove a unique mechanism or a general advantage of JEPA.

## Measurements

Use ordinary calibration only, ridge 0.01 with free intercept and
per-future relative L2 error. Average the two futures per family, then
families within each fit. Compare paired seeds within each cohort.
The primary outcome is sharp gradient magnitude from separately
fitted signed components. Let D, J and R be mean errors of direct,
unmodified JEPA and radial. Require D > J and R − J > (D − J)/2
in each cohort and after every single paired seed omission. Report
paired effects, ranges and exceptions. No pooling and no new
independence claim from these previously examined panels.

Apply the same rule descriptively to center and to predicting scalar
magnitude directly. For actual density and magnitude calculated from
predicted density, check J > D and J − R > (J − D)/2, also for
center. Include ordinary panels and failures. A reversal past the
control counts as crossing halfway. Do not select a model on these data.

## Checks

Use CPU only, two cores and 4 GiB per project, one math thread per
worker. Exercise a quick project first. Check historical control
backbones exactly, identical common training prefixes, held errors
against independent least squares and periodic differences within
1e-8 absolute error, and exact scores and tensors after a clean replay.
Retain both study projects with parent revisions and new design edges.
Verify exported products, backup receipts and zero remaining work.
