# S3 · Inspect the forecasts behind a ranked scene

## Before changing the evaluators

The B49 controls returned rankings without a prediction trace for any
of the three projects. Reproduce this on a private B38 plume checkout.
Use the existing case reader. Show the actual and forecast peak density
and its grid cell separately on each branch, plus the selected score at
each available horizon. The rollout has 48 horizons. JEPA predicts one
future at step 16. Do not interpolate. Omit a response score when both
reference futures coincide. Retain the original metric definitions and
all original scores. Peak location helps inspect a result but cannot
by itself identify a mechanism.

On CPU with CUDA hidden, check the archived JEPA fits and plume pilot
weights on both held-out panels. Require exact score and field equality
to the original CPU products. Check every trace against the saved fields
and the terminal metrics. Use a separate disposable PostgreSQL database
and copied storage. Require an evaluator-only edit to schedule no fit or
data work, leave the same dataset and weights current and produce a
trace from the new evaluation in CLI and Python. Require zero builds
afterwards. Keep the retained study checkouts and original scores intact.

## Results on 30 December 2026

Applied the evaluator changes to a checkout based on f229b64a. Verified
both December 28 archive checksums before extraction. Used the plume
pilot's exported run IDs from `check.json` (the older `original.json`
IDs refer to a different storage location) and the JEPA study's
`runs.json`. Ran each evaluator with the matching SafeTensors file and
split, one PyTorch thread and CUDA hidden. No additional fits.

| CPU study | Fits × panels | Case evaluations | Matching score rows | Trace rows | Largest JSON in bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plume pilot | 4 × 2 | 96 | 576 | 4,608 | 217,315 |
| Action and blind JEPA | 8 × 2 | 192 | 768 | 192 | 3,805 |

All saved arrays and score rows matched exactly. For each metric and
case, the production reader returned the expected terminal value.
Checked peak descriptions against the two saved fields and recalculated
each available rollout metric from the fields within 1e-12 absolute
error. The first eight frames after the initial frame have identical
reference futures and no response score. JEPA gives one observation
per scene. See the [pilot](../../../examples/plume-world/README.md)
and [JEPA](../../../examples/plume-jepa/README.md) examples for commands.

In a separate restored B38 project on PostgreSQL 16, the worst
validation scene by endpoint error was scene 50. The original reader
returned an empty trace. After adding the evaluator source and declaring
the report, the plan called for one evaluation and reused both inputs.
All 72 score rows and the dataset and fit product records were identical.
CLI and Python returned matching 48-step series on all six rankings.
Offset 1 selected scene 83. The next plan scheduled zero builds.

For scene 50 the relative error was 5.62% at step 1, 47.57% at step 8,
94.48% at step 16 and 92.14% at step 48. Much of the error was already
present when the commands first diverged. This observation alone
cannot attribute the error to a particular model component. This
check measures evidence availability. Diagnosis time remains open.

Keep the trace check separate from earlier timing results. New
evaluations write and verify an extra file. Earlier products retain
their original contents. The private forecast-traces-2026-12-30
directory contains the replay scripts, raw checks and copied project
history. Regression tests cover prefix scores, undefined response,
a tied maximum, the single JEPA step and the generated dependencies.

```sh
PYTHONPATH=.:tests CUDA_VISIBLE_DEVICES='' python -m unittest \
  test_tuldok_plume_world test_tuldok_jepa test_tuldok_jepa_components \
  test_tuldok_project_case_inspection test_tuldok_research_benchmark
```
