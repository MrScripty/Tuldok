# M10 · Does emphasizing the response harm the shared forecast?

[W37](https://github.com/MrScripty/Tuldok/pull/431) found lower
mean response error but higher midpoint error against rotation. The
arms diverged from initialization. Test whether changing the last 128
updates of the *same* JEPA training history produces this tradeoff.
Use only W37's twelve paired trajectories, training products and
ordinary calibration split. Keep the original test scores out of the
new comparison. This tests late optimization in a particular simulator.

Replay through update 559 on one CPU thread per seed. Branch the complete
training state including EMA, AdamW moments and step counters. Feed every
branch the original remaining batches through step 687. The first branch
must reproduce the original final tensors exactly.

* Paired continues with base smooth L1 plus four times smooth L1 on
  half the difference between latent forecasts versus teacher targets.
* Base removes the extra term.
* Scaled uses the base gradient multiplied by the ratio of the paired
  gradient norm to the base norm at its own current state and batch.
* Balanced adds four times smooth L1 on the midpoint to the paired
  objective. Match its gradient norm to paired in the same manner.

Use the full online parameter vector before the original unit clipping.
Reject zero or nonfinite scaling norms. Matching does not equate
parameter displacement under AdamW. Measure norm agreement and step
lengths. Scaled tests gradient direction while controlling the local
gradient norm. Balanced explores whether adjusting the learning signal
to the shared component helps. Neither identifies individual layers.

Refit the original affine density probe at updates 559, 560, 575 and
687 on the same 32 calibration families. Test on 64 fresh families
starting at 67000000, both ordinary and sharp, step 8 to 16. Use
the Tuldok paired error probe for each family. Normalize by the mean
energy of its two targets. Average families equally within each seed.
Report shared and response contributions, total squared error and gain.

Primary question at 687 on sharp plumes. Does paired versus scaled
increase shared error AND decrease response error? Require both
two-sided 95% paired t intervals across twelve seed differences to
exclude zero in those directions. Treat other comparisons, steps,
the ordinary panel and family counts as descriptive. Replays add no
independent seeds. Do not select a winning checkpoint on this panel.

Retain the states, draws, fields, cases and verification scripts with
the original project locally. Check against the independent W37 replay,
recompute scores from arrays by a second method and verify the shared
start, gradient scaling and endpoint. Record runtime and overhead of
the new diagnostic. Test its decomposition, scope limits, degenerate
responses, invalid inputs and use on mixed precision CPU tensors.

## Follow-up after reading the first scores

Balanced and scaled have nearly identical average errors. For quadratic
loss the midpoint and response losses sum to the original mean pair
loss, so balanced would just multiply base by five before normalization.
Check the smooth L1 regime and gradient vectors on all 128 updates of
the balanced trajectories. Compare with the paired gradient direction
at those same states. Restore the saved AdamW and model tensors at step
559 and verify the subsequent states. Treat this as exploratory.

## Exploratory control for step length

Mean parameter displacement per update differed between paired (0.00964)
and scaled (0.00786) even after gradient matching. From the same saved
fork, use scaled gradients and AdamW moments. At each of the 128 updates,
also take a disposable paired step from the same local state. Rescale
the online parameter displacement of the scaled branch to match that
step's length including decay. Keep the scaled moments, then update EMA
once. Require relative length error below 0.001. This matches local
length, allowing trajectories and the lengths along them to diverge.

Refit the same readout, evaluate only step 687 for this new branch,
paired and scaled on 64 new ordinary and sharp families starting at
68000000. Compare paired minus each control. Does matching local step
length remove the average midpoint penalty? Report the response and
total too. Keep this descriptive given the prior findings and reused
seeds. Check the replay against the independent archive.
