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

## What changed the weights?

**The larger signal at the predictor output did not always change
the weights more.** Under equal weights, the density gradient was
larger at the output in 32 of 32 observations. Removing density had
a larger effect on the actual update in 22 of those observations.
The observations are four snapshots of eight fits. They are dependent.

Each entry counts seeds out of eight where density had the larger
effect. Read the final columns as alternatives. Both use the same
clipped gradients. Fresh resets AdamW and Actual keeps its history.

| Density weight | Step | Output | Shared gradients | Clipped | Fresh | Actual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 8 | 7 | 7 | 6 | 6 |
| 1 | 32 | 8 | 2 | 2 | 2 | 2 |
| 1 | 128 | 8 | 6 | 6 | 5 | 7 |
| 1 | 687 | 8 | 7 | 7 | 7 | 7 |
| 0.1 | 1 | 3 | 2 | 2 | 3 | 3 |
| 0.1 | 32 | 0 | 1 | 1 | 1 | 0 |
| 0.1 | 128 | 0 | 1 | 1 | 1 | 0 |
| 0.1 | 687 | 0 | 0 | 0 | 0 | 0 |

Clipping changed individual ratios but flipped no ordering. Retaining
optimizer history instead of resetting it reversed two comparisons
per trajectory group. Under equal weights the count of 22 at both
the raw gradient and final step stages hides two individual changes.

In the exploratory step 32 check, all eight equal-weight density
signals were still larger just before the predictor's final layer
normalization. Backpropagating through the network changed how much
each direction moved the shared weights. In five seeds this reversed
the ordering even when each example's parameter gradients were
measured separately and their squared norms added together. A sixth
reversed when contributions across examples were summed. Gradients
pointing in different directions can cancel in that sum.

For seed 251, the density to JEPA ratio was 2.203 at the output,
2.001 before normalization and 1.168 for stacked example gradients.
It fell to 0.645 after summing across the batch. Removing density
changed the final step by 0.002557 in L2 distance, removing JEPA by
0.002764. The ratio was 0.925. This localizes one source of the
earlier puzzle. It does not explain the final held-out score or
establish how to balance losses for other models.

[All checkpoints](m9-effects.csv) report density removal divided by
JEPA removal at each stage. For gradients, removal is the norm of
the difference between the full gradient and the gradient with that
term disabled. First refers to JEPA, second to density. The zero
branch retains decay and momentum. Its length is not an additive
share of the update. See the [step 32 traces](m9-step32.csv) for raw
norms of JEPA (L) and density (D) and the corresponding ratios.

## Reproduction and limits

On December 28, 2026 we used CPU PyTorch 2.14.0, one thread per fit.
Run the public example from the repository root with NumPy, CPU
PyTorch and SafeTensors installed. The short run uses seed 251 and
stops at step 32. The full run generates the training panel locally.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/tests"
python examples/plume-jepa/optimizer_effects.py
python examples/plume-jepa/optimizer_effects.py --all > effects.json
python -m unittest test_tuldok_optimizer_effects test_tuldok_probes test_tuldok_jepa test_tuldok_decoder_diagnostics
```

Protocol 723b0c7d preceded the probe. The public example at 54270845
matched all 64 observations exactly. All 19 tests passed. The private
jepa-optimizer-2026-12-28 companion has the 64 pre-step checkpoints,
fork weights and scripts linked to W26 fit IDs and digests. Rebuilding
all 256 branches from those checkpoints reproduced every selected
parameter exactly. NumPy whole-vector arithmetic agreed on 448 values
within 4.45e-16. The layer normalization derivative check used an
independent formula. Summed per-example gradients agreed with batch
backpropagation within the planned tolerance.

We timed the 687-step loops with and without measuring four updates,
alternating order within four CPU workers pinned to logical CPUs
6, 8, 10 and 12. Both executions reproduced all training windows,
losses, gradient norms and final tensors of all 16 original W26 fits.
Control and instrumented medians were 6.18 and 6.24 seconds. Median
paired overhead was 2.46%, with a range of −5.17% to +21.30% on a
shared desktop. This includes cloning and interventions. It excludes
initialization, writing the snapshots and offline verification. These
timings are descriptive and do not predict GPU overhead.
