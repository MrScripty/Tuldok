# S8 · Which forecast steps contributed to the final plume error?

## Before measuring

At 99f0d678 the plume viewer shows error by step and can account
for mass changes. The largest immediate error need not make the
largest contribution at step 48. Add an optional diagnosis to the
existing comparisons, with no new fits or changes to the scoring
rules. Keep the two commands within a family and retain both run
identities. Use CPU only.

For a transition from forecast p and truth y to truth z, let A
be the five-path transport matrix computed from p and B the one
computed from y under the same command. Split the next error into
A(p − y), the propagated previous error, plus By − z, the one-step
error, plus (A − B)y, the effect of changing the routing weights,
plus the residual between the saved prediction and Ap. Work in
FP64 with the model's FP32 weights. Project each new term onto
the final error direction after propagation through the remaining
forecast matrices, dividing by the norm of the final truth. Apply
the transposed matrices in reverse time, keeping only one step's
weights. This accounting follows the observed path. It cannot
predict the effect of retraining or intervening at a particular step.

Require each sum to match step 48 relative L2 within 1e-9, every
saved transition to match CPU replay within 1e-5 per cell, and the
sum of absolute projected residuals below 1e-5. Reject undefined
relative errors and broken trajectories. Explicitly mark a perfect
endpoint where the error direction is undefined. Check a known
cancellation, periodic edges, both rules, both commands, browser
navigation, step zero, optional mass display and unchanged defaults.

On both original CPU pilot seeds, repeat the calculation independently
by pushing contributions forward with modular source and destination
indices. Check all steps within 1e-9. For scene 33 Turn at seed 17,
report the largest absolute net contribution, its sign, and the totals
of both terms. Compare with step 9 from S7. For all 12 test families
report aggregate signed amounts and counts of negative net steps.
Measure extra diagnosis time and file size. These are descriptive
checks on existing forecasts. No new model comparison or speed claim.
