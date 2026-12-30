# R14 · Stop a fit between scheduled saves

## Protocol before implementation

B33 repeated two updates on each restart. For a planned interruption
the researcher can ask a participating trainer to save the next safe
state. Keep immediate cancellation, resource limits, ordinary errors
and unexpected crashes independent of this choice.

Exercise a live committed recipe in a private PostgreSQL project. Opt
in after constructing the trainer. A request must be specific to one
running attempt, retryable, and incapable of publishing a partial
product. Test refusal before opt-in, a late request, an invalid save
and ordinary cancellation. A trainer that exits unsuccessfully without
a verifiable completion receipt must not be credited with a save.
Use the existing review and integrity checks when continuing.

Use the model-families sound pilot at seed 17, 240 updates, unchanged
training settings on one CPU with a 3 GiB limit. Request a stop after
observing at least 150 updates. The ordinary midpoint is update 120.
Check that the stopped attempt has a later verified checkpoint and zero
logged steps to repeat. Continue that exact step. Require all 240
training rows and final weight tensors to match an uninterrupted run.
Report request to exit and remaining work. Include any missed window
or failed comparison. Keep the runs and evidence privately. This tests
lost work on a planned interruption, not speed against a competing tool
or protection from unplanned failures.

## Follow-up after the audio study

The audio trainer completed before requests from fresh CLI processes
reached it. Repeat on the model-families policy gradient controller
at seed 17 with its custom optimizer. Use a fresh CLI process after
observing 210 of 360 updates, past the periodic save at 180. Use the
same single CPU, memory cap and equality checks. Accept a missed
window as a failure to demonstrate the stop, preserving the completed
fit. Do not delay the trainer to make the window easier to hit.

## Observations on December 29, 2026

The initial implementation at 1e291f36 passed the controlled command
tests. In two sound pilots, fresh CLI requests begun after steps 150
and 151 reached the trainer after its final update. Importing the CLI
entry point first and calling it after 150 also missed. The three
successful fits kept their products. Profiling a separate CLI call
identified module imports as a substantial startup cost.

Limit registration to the training loop and allow requests through
the local Python interface. From a running interpreter with the build
module loaded, the first request at 150 reached the sound trainer at
174. Continuation failed because the trainer required the exact
midpoint. A regression test reproduced this at 9 of 12. Keep checking
the identity, compatibility, saved clock and payload, and allow
intermediate updates. Repeat from a fresh project because the trainer
source is part of the compatibility key.

| Pilot | Request | Observed | Saved | Remaining | Request through build return |
| --- | --- | ---: | ---: | ---: | ---: |
| Sound at 618a8387 | Python | 150 | 174 | 66 | 0.788 s |
| Policy at c7cb60c4 | New CLI process | 210 | 353 | 7 | 3.437 s |

Both continuations reported zero logged updates to repeat. Concatenating
the traces gave exactly the uninterrupted bytes for all 240 and 360
steps. All four tensors per fit matched. A separate offline check used
the NumPy reader, hashed each tensor, verified both state files and
manifest hashes per run, and checked the child confirmation against
the selected parent. The CLI audit also verified both slots in each
parent. The cancelled attempts published no finished model.

These are single runs on a busy CPU. In particular, 143 more policy
updates completed while requesting a stop. This is unsuitable for a
strict step limit. Training can continue during startup, and an
unexpected interruption can still lose all work since the last save.
No GPU or comparative performance claim follows.

## Reproduction

Use the [family pilot](../../../examples/model-families/README.md)
with Linux, PostgreSQL 16, Python 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5,
SafeTensors 0.8.0 and one math thread. For each recipe, prepare fresh
control and interruption projects using `--pilot`. Build just
`recipes/sound-s17` or `recipes/control-s17` with `--yes`. Read complete
lines from the running attempt's output/trace.jsonl every 5 ms.
At the threshold above use [the Python call](../../contracts/script-v1.md#ask-a-trainer-to-save-and-stop)
or [the CLI request](../../contracts/project-folder.md#stopping-at-a-safe-training-boundary).
Inspect the stopped run, save a plan with `--continue-from RUN STEP IDENTITY`
and build that review. Require both checkpoint audits and compare the
joined trace and final SafeTensors to a fresh uninterrupted build.
The private stop-recovery-2026-12-29 collection includes both projects
per task, earlier failures, CLI output, scripts and an offline check.

The 28 tests below passed. Both private 8 MiB volume tests from R8
also passed. An earlier 138-test run including continuation, builds and
decoder benchmarks passed 135 with those two volume tests skipped.
The remaining decoder fingerprint failure reproduced separately on
unmodified main at 53d870ca and is tracked in B36.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m unittest -v test_tuldok_checkpoint_stop test_tuldok_model_families \
  test_tuldok_checkpoint_training test_tuldok_project_v1
```
