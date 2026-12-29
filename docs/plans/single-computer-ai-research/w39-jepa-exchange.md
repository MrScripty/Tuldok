# W39 · Which part of the trained JEPA changes the forecast?

## Protocol before computing the new panel

M10 changed the final 128 updates after a common start at step 559.
The paired branch kept the extra response loss. The scaled control
matched the local gradient norm while optimizing the ordinary loss.
Each branch then refitted its own linear density readout. The endpoints
changed together. Does swapping only the trained predictor recover
a response improvement at the cost of shared forecast accuracy?

Use all twelve paired and scaled step 687 states from the M10 archive.
Never mix seeds. Cross the context encoder, residual predictor and
affine density readout independently, making eight assemblies per
seed. Include the intercept with the readout. Only use the online
encoder for inference. Reproduce both native branches on their old
panel before interpreting swaps. Leave weights frozen. Swapping
components is meaningful as an intervention on these actual tensors
because the branches share their initialization and first 559 updates.
It need not respect a learned change of coordinates. It cannot identify
a unique cause in a nonlinear network.

Evaluate fresh families 69000000 through 69000063, ordinary width and
half width, forecasting step 16 from step 8 under both commands. Keep
paired commands and matching family IDs across all assemblies. Check
for repeated initial fields across training, calibration, prior evaluations
and new families. Use a separate two-seed, four-family pipeline check
from 70000000. This reuses fitted states and adds no independent seeds.

The primary comparison on sharp plumes replaces the scaled predictor
with its paired counterpart while keeping the scaled encoder and scaled
readout. Candidate minus baseline, equal weight per family then per
seed. Use the same normalized squared midpoint and response errors as
M10. Require both a negative upper response bound and a positive lower
midpoint bound on two-sided 95% paired t intervals across seed
differences. Assume independent, approximately normal seed differences
on this fixed panel. No choice of layers or endpoints after seeing
results. Report individual misses even when the mean points as expected.

Report the complete native contrast, reciprocal predictor replacement,
readout-only and encoder-only replacements and interactions descriptively.
As a compatibility check, also recalibrate each encoder/predictor
combination on the original 32 ordinary calibration families with ridge
penalty 0.01 and free intercept. Report the remaining error on both
domains and mean relative density error per future. A matched aggregate
can hide individual reversals. Retain per-family results.

Use Tuldok to build a private Git analysis project from local, declared
weights. Repeat independently with the replay states. Compare every
measurement, check the full error decomposition and direct forward
calculation, verify a note-only change schedules zero work, and retain
the runnable study and limitations. CPU only.

## Additional control after the primary result

Replacing the predictor alone increased sharp shared error by 0.017756
while the response change interval included zero. Recalibrating the
readout reduced the shared increase to 0.003401. Is an additive offset
sufficient? This is an exploratory follow-up prompted by that result.

On a new panel from 71000000 through 71000063 use the same scaled
encoder and paired predictor. Compare the original scaled readout
with two adjustments estimated exclusively on the same 32 ordinary
calibration families. First hold its coefficients fixed and set only
the intercept to center the residual across calibration cells. Then
refit all coefficients and the intercept as in the main study. Keep
the original scaled model as a reference. Use both domains.

Test whether the intercept alone recovers more than half of the
reduction from the full refit on sharp plumes. Require a positive
lower 95% paired t endpoint for both original minus refit and original
minus twice the intercept adjustment plus refit on the shared error
scale. Report both even if the total reduction is uncertain. Check
identity of the response contribution before and after adding a
constant and of all centered midpoint errors. Verify by recomputing
means and the least-squares readout independently. No new training
seeds. Testing a new family panel leaves dependence on the earlier
choice of trained models.
