# M9 · Which loss changes the optimizer step?

## Protocol and acceptance

The W26 plume study measured gradients at the prediction tensor.
At initialization, the mean density to JEPA norm ratio was 8.56.
That comparison cannot tell us how much either objective changed
the update after backpropagation, clipping and AdamW. Use the frozen
W26 project, train split and both mixed objectives. Do not select
or evaluate a new model on held-out labels.

Replay all eight seeds per objective on CPU with one thread per fit.
Use the identical sequence of 687 batches per fit. At steps 1, 32,
128 and 687 take the same pre-step model, optimizer state, gradients
cleared and batch. Keep each existing coefficient unchanged or set it
to zero. Run one update for each combination, including explicit
zero gradients for both terms so momentum and decay remain active.
Clip the whole model at 1. Measure the online encoder and predictor
together. Exclude the EMA and density head from the measured vector.
Retain the original head in all four steps, including clipping.

Compare the distance of the joint result from the result without
density against its distance from the result without JEPA. On the
equal-weight trajectory, was removing density more consequential
for every seed at every sampled step, as the feature gradient norm
ordering might suggest? One counterexample refutes that pattern.
Report every reversal, tie and time point for both coefficients.
Also measure the interaction after subtracting both individual
effects from the joint effect relative to zero gradients. No causal
claim about final metrics follows from a one-step intervention.

Add a bounded trainer-side PyTorch probe in tuldok_log/probes.py.
Use five named snapshots supplied by the trainer. Check input
contracts, compare against independent vector arithmetic, test
non-additive and zero effects and preserve existing observation APIs.
Document limits in docs/contracts/project-folder.md. Test on CPU
with CUDA hidden. Retain the private scripts and replay data, including
pre-step model and optimizer state, batch indices and all four results.
Require the original trajectory to match W26 tensors, batch stream
and per-step losses exactly. Verify each fork against the stored state,
check the probe against NumPy within 1e-9 absolute and relative error
and report timing with and without the diagnostic. Record negative
results. Keep scope to this diagnostic on a separate branch from main.

## Follow-up on observed reversals

The initial probe at e5f40fe1 found ten of 32 equal-weight comparisons
where removing the larger feature signal changed the update less.
The strongest cluster was at step 32 (six of eight). This rules out
the proposed universal ordering. It leaves open where it changed.

Use all 64 saved states without further training. For the same
three active combinations compare the conditional removal distances
in shared parameter gradients, clipped gradients, a fresh AdamW step
with the same learning rate and decay, and the actual AdamW step.
Fresh means resetting both moment buffers and the step counter
together. Keep clipping over the entire network, including the head.
Verify original post-step tensors again. Tabulate transitions per
state and the step 32 subset. Treat these comparisons as exploratory.
A reversal under reset would implicate optimizer history in that
specific local contrast. It would not identify one buffer or prove
an effect on held-out accuracy.

At step 32 all six equal-weight reversals already appeared in the
shared parameter gradients before clipping. As an exploratory location
check, measure the two loss gradients on either side of the final
normalization. Compare the stacked per-example parameter gradients
and the gradient summed across the batch. Reconstruct the original
feature ratio and the shared gradient ratio. Use all eight equal-weight
step 32 states. The summed gradient should match the original
backward pass within 1e-5 absolute or relative tolerance in FP32.
