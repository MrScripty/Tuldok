# Does the readout change which plume model wins?

## Protocol for W17

A frozen model predicts the next plume state. We want the strength
of its fronts, measured by the magnitude of a centered periodic
density gradient. Is the apparent JEPA advantage on this transfer
task sensitive to whether we teach the readout the operator?

Use six matched pairs of existing JEPA and direct density training
runs with seeds 71, 83, 97, 109, 127 and 139. Rebuild without tuning.
Give both methods the same 32 ordinary calibration families
(4,000,000 through 4,000,031) and no evaluation labels. Fit an
affine ridge regression with penalty 0.01 and a free intercept to
each model's 16 predicted features. Either fit the gradient magnitude
directly or fit density and apply the known operator afterwards.
Both targets come from exactly the same density frames. Neither
method uses the original model head. Preserve raw predictions.

Use fresh families 5,000,000 through 5,000,063 with both futures and
the same actions for ordinary and half-width initial plumes. Score
relative L2 per future and average within family, then across families.
The primary result on sharp plumes is the JEPA minus direct error gap
using the known operator minus that gap when learning magnitude.
Require a change above one percentage point in absolute value and
a two-sided paired 95% t interval across six seed pairs excluding zero.
Report both gaps separately to check for any ranking reversal.
Ordinary plumes and the individual method errors are descriptive.
Inference is conditional on the fixed calibration and test families
and assumes independent, approximately normal paired differences.

Verify no initial state overlap, check original model bytes and
independently recompute the readouts, predictions, scores and
interval. Use one CPU thread per trainer with CUDA hidden. Preserve
the complete project and test that a fresh build reproduces it.
