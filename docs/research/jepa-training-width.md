# Does changing the training data change which plume model wins?

## W28 protocol

Reproduce the [twelve pairs](../../examples/plume-jepa/REPLICATION.md)
and change one training input. Halve the widths of the four initial
plumes for every training family. Keep the same centers, random draws
and commands. This also changes mass and the downstream dynamics. It
does not isolate a single frequency band. Keep calibration and both
test panels fixed. The [calibration experiment](https://github.com/MrScripty/Tuldok/pull/418)
changed the examples used to fit the readout. Here the predictors
themselves train on the altered distribution.

Cross ordinary and narrow training with direct and JEPA objectives.
Keep the original matched convolution budgets (698 direct updates,
687 JEPA, including warmup). Reuse the original twelve seeds, with
96 training, 32 ordinary calibration and 64 test families, both
futures and both test widths. Hold initialization and sampled windows
fixed within seed and objective. Use single-threaded CPU PyTorch and
hide CUDA. No tuning, exclusions, optional stopping or new samples
from replays. A separate quick profile checks wiring only.

Score the same gradient magnitude on both paths. For each seed take
JEPA error minus direct error under each readout. Subtract the gap
when learning magnitude from the gap when learning density first.
The primary contrast is that difference on sharp tests after narrow
training minus the same difference after ordinary training. Use
relative L2 error, averaging futures within scene then scenes within
seed. Require a decrease over one percentage point with a two-sided
paired 95% t interval below zero to support attenuation. Assume roughly
normal independent seed differences conditional on these fixed data.
Check the mean rankings separately. Report all outcomes including
the ordinary test panel. This is a mechanism study on known cases,
with no fresh generalization claim.

Verify generated panels, fit records, window streams, all original
weights and the independent solution for every forecast and score
within 1e-9. Repeat from a clean clone and empty storage. Require exact
learned tensors and score agreement. Retain both projects and inspect
whether the native paired analysis recovers the interaction.

## Execution comparison

Measure the complete build after environment connection from empty
storage. Use one CPU thread per command, up to four evaluations,
zero GPUs. Compare the present serial recipe launches with a fresh
replay allowing at most four simultaneous independent CPU recipes.
Require at least 10% lower elapsed time with identical products by
the above scientific checks. Include startup, dataset construction,
training, evaluation and publication. Exclude export and verification.
Record CPU and memory observations and any failed attempts. This
single paired measurement on a shared workstation tests workflow cost.
It cannot establish sustained speed or relative GPU efficiency.

## Result and follow-up question

The attenuation criterion failed. On sharp tests narrow training
**increased** the gap between the readouts from 9.21 to 15.12
percentage points. The paired change was +5.91 points (95% interval
+2.36 to +9.45), positive in eleven of twelve seeds. The ordinary
test change was +1.11 (−2.42 to +4.64). The original 24 trained
controls matched the archived replication exactly.

The biggest shift was in JEPA's density-based estimate of front
strength, from 35.48% to 48.69% error. This could reflect a mismatch
between narrow training and ordinary calibration. Before interpreting
the difference as lost information, refit both readouts on sharp
versions of the same calibration families for all 48 frozen predictors.
Repeat the same training contrast at that calibration width. Also
score density itself. Compare all ordinary-training controls with
the prior calibration intervention. This follow-up is exploratory
because we have examined the test scores. No weight updates, changes
in commands or additional independent fits.
