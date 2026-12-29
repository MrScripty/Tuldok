# W50 · Which part of the first update carries the head effect?

[W49](https://github.com/MrScripty/Tuldok/pull/467) found that changing the
initial direct training head from 227 to 233 reduced sharp gradient
error via density by 2.49–5.24 percentage points. The first backbone
updates were almost perpendicular. This does not show whether their
difference mattered at step 698. Freeze the following before training.

## Intervention

Use the same two selected initial backbones and the same two sampling
streams, crossed. For each block train both head variants on the
identical first batch. At the end of update one, independently choose
the donor head seed (227 or 233) for three parts of the training state.

1. The context and predictor parameters.
2. AdamW first and second moments for those parameters.
3. The supervised head parameters and their AdamW moments together.

Keep all step counters at one. Keep the unused frozen target fixed.
Use all eight combinations within all four blocks. Continue with the
same remaining 697 batches, clipping and optimizer. Each recipe
performs 699 updates including one discarded donor update, with 698
on the effective trajectory. Charge three warmup computations before
the 696 measured ones. Retain both candidate states and the assembled
state for verification. Require the eight unchanged paths to reproduce
W49 weights and predictions exactly. Use the W48 JEPA forecasts from
the same stream as fixed comparators. No JEPA refitting or tuning.

## Decision fixed in advance

The primary score is direct relative L2 error in gradient magnitude
via density, averaged over both futures per family then equally over
64 sharp families. Use the W49 calibration and readout procedure.
Measure benefits as reductions in percentage points. Within each
block compare with the benefit of switching all three parts together.
Require a positive full benefit in every block.

Call the first backbone update (parameters and moments together)
sufficient for most of the benefit only if changing both donors
recovers **more than half** of that block's full benefit with head
state held at 227, in all four blocks. Test head state alone using
the same rule with both backbone components held at 227. Report all
eight combinations, individual component effects at fixed settings
and interactions. Avoid assigning additive shares when components
interact. Also report the ordinary-width panel, learned magnitude
and counts of the same families favoring JEPA on learned magnitude
and direct via density against each JEPA initialization. No claims
about unseen seeds, other tasks or the first update of JEPA itself.

## Verification

Use the original CPU replication environment, one thread per trainer,
at most two concurrent trainers, a 3 GiB group and CUDA hidden. Run an
eight-update wiring profile with separate seeds and families first.
Check donor provenance, including optimizer tensors, before accepting
the findings. Independently reconstruct the first update and the next
batch, verify all predictions and scores with a second readout solver
at absolute and relative tolerance 1e-9, and check all reported
decisions against saved observations. Require exact tensor, forecast
and decision agreement on a clean rebuild, then zero work on replan.
Retain both projects and outputs. Stop a build on the first failed
recipe or after 15 minutes. Use private PostgreSQL and local files.
