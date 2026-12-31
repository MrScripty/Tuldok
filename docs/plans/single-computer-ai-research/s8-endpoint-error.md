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

## Findings on 30 December 2026

**The later Gather checkpoint had a smaller one-step contribution
and a larger routing contribution.** On the same 12 validation families
in the interrupted S6 trajectory, the routing term rose by 1.314 points
and the one-step term fell by 0.527. Their sum, including the small
residual, accounts for the 0.788 percentage point increase reported
by the original evaluator.

| Training update | One-step contribution | Routing contribution | Final relative error |
| --- | ---: | ---: | ---: |
| 2,500 | 53.883 points | 10.317 points | 64.200% |
| 3,500 | 53.356 points | 11.632 points | 64.988% |

These are contributions to the final error. The one-step column
includes propagation through subsequent transitions. Each checkpoint
has its own transport matrices and final error direction. Comparing
the two decompositions cannot establish the effect of replacing one
matrix. [Checkpoint identities and means](s8-checkpoints.json).

### Original CPU pilot

For seed 17 on scene 33, Turn, the largest contribution by magnitude
for Gather occurred at step 9, the first command after the fork and
the step examined in [S7](s7-plume-mass.md). It added 3.355 points.
Across the whole forecast, one-step error contributed 69.463 points
and routing added 11.797. For Scatter, step 9 added 0.132 points.
Its largest contribution came at step 41 with +0.348 points. Routing
offset 0.312 of its 11.854 one-step points over the forecast.

![Turn on scene 33 with both forecasts aligned to step 9](s8-scene33.png)

Each row below averages both commands for each of 12 test families,
then averages families. The last column counts individual steps with
negative net contributions out of 1,152. Shared prefixes recur across
commands and their projections can differ because the futures diverge.
These counts are descriptive and provide no independent replicates.

| Rule and seed | One-step points | Routing points | Negative steps |
| --- | ---: | ---: | ---: |
| Gather 17 | 58.175 | 9.707 | 104 |
| Gather 29 | 57.114 | 9.766 | 100 |
| Scatter 17 | 8.052 | −0.097 | 39 |
| Scatter 29 | 8.324 | −0.111 | 27 |

### Verification and cost

The [independent calculation](s8_check.py) shares the network and its
logits. It propagates every injected field **forward** using NumPy
and periodic indices, checks the complete error field at each step
and projects only at the endpoint. Across 4,608 transitions in 96
forecasts all three contributions matched the reverse implementation
within 7e-17. The maximum sum of absolute projected residuals per
forecast was below 2.55e-7. All original fields and peak locations
matched. [Pilot run IDs, tolerances observed and sizes](s8-pilot.json).

With one CPU thread on a Core Ultra 9 275HX under PyTorch 2.14.0+cpu,
the optional calculation took 0.50–0.67 seconds per model over
12 families. The full comparison grew by 161,954–161,967 bytes per
seed. These four timings exclude loading, serialization and the
independent check. An earlier run sharing the CPU with tests took
longer. No competitive timing conclusion follows.

The S6 comparison used an isolated restore and the original trainer
and PyTorch 2.10.0+cu128 with CUDA hidden. All 24 family scores across
the two displayed checkpoints matched reconstructed endpoints within
1e-9. The complete scores.json stayed byte-identical, including the
two other checkpoints. The private plume-error-2026-12-30 archive
holds the pilot and validation viewers, measurements and checks.

### Repeat

Follow [the example](../../../examples/plume-world/README.md#trace-the-final-error-back-to-earlier-steps)
or add `--error-budget` to the [S7 restore](s7-plume-mass.md#reproduce)
command. Use a new destination. To check the retained original CPU
pilot, set PILOT to its verified directory containing pilot-17.html,
pilot-29.html and outputs. Use an empty OUT directory and local
headless Chromium in BROWSER. Run from the repository root.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/tests:$PWD/examples/plume-world"
plan=docs/plans/single-computer-ai-research
taskset -c 4 python "$plan/s8_check.py" "$PILOT" "$OUT"
for file in "$OUT"/*.html; do
  node examples/plume-world/check_viewer.cjs "$file"
done
python -m unittest test_tuldok_plume_world
```

All 24 tests passed with a private PostgreSQL 16 database, including
the managed quick comparison and evaluator reuse. Browser checks at
375, 640, 960 and 1440 pixels passed for six pilot exports and the
checkpoint comparison. Five instrumented viewers checked 240 jumps,
including playback interruption and clearing the selection at step zero.
