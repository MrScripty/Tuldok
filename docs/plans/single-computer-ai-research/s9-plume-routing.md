# S9 · Does density feedback explain the worse plume forecast?

## Before implementing or measuring the intervention

[S8](s8-endpoint-error.md) decomposed the final error at Gather
updates 2,500 and 3,500. The later checkpoint lost 0.788 percentage
points. The signed contribution from changes in routing rose 1.314
points. That accounting holds the recorded path fixed. What happens
if the model makes different routing decisions during the rollout?

Use the same interrupted S6 trajectory and 12 validation families.
Reproduce S8 first. Keep each checkpoint, action and starting field
fixed. At each affected step feed the true **previous** density into
the network that chooses the five weights. Apply those weights to
the model's own evolving field. Never replace the transported density,
supply the next truth to the network or change the training. This
uses information unavailable to a free forecast. Exclude it from
ordinary scores, selection, and test evaluation.

Compare four policies. Free uses the ordinary forecast. Prefix
guides routing only through step 8, before the command fork.
Suffix guides only steps 9–48. Full guides every step. For each
report step 48 relative L2, average the two commands per family,
then average families. Compare late minus early on identical cases.
The primary result is the free gap minus the full gap. A positive
difference means feedback increased the late disadvantage. Only
call it a reversal if the full gap is negative. Report family signs,
both commands, and the same result leaving out each family. Use
prefix and suffix descriptively, including the interaction computed
as full minus prefix minus suffix plus free in the checkpoint gaps.
Do not treat commands or checkpoints as independent replications,
or infer how a retrained model would behave.

Require verified parentage, trainer and data compatibility, identical
default outputs and scores, and an independent replay of all four
policies at both checkpoints. For the replay construct the routing
inputs and neighbor lookup explicitly. Check each command endpoint
within 1e-5 relative L2 units and the reported arithmetic within
1e-12. Test a model insensitive to density, a model sensitive to it,
a broken input and the fork boundary. Reuse routing work from the
existing teacher prediction. Count network evaluations and measure
elapsed cost for the full diagnostic. No comparative speed claim.

Use the S7 restore procedure, CPU only, PyTorch 2.10.0+cu128 with
CUDA hidden, one math thread on CPU 4, a 4 GiB client limit and no
swap. Keep the original pilot and desktop library untouched. Archive
the derived comparison with source IDs and the earlier scores.

## Result on 31 December 2026

**Guiding the routing network reduced the later checkpoint's
disadvantage by 0.633 points. It made both checkpoints worse.**
The early error rose by 1.011 points and the late error rose by
0.378 points. Feeding back the prediction helped the earlier model
more. Access to the previous true density did not rescue either
forecast. The later model still lost on average under all four rules.

The two error columns are percentages. Gaps are late minus early in
percentage points. Each command column covers the same 12 families.
Lower error is better. [Per-command data and checkpoint identities](s9-routing.json).

| Routing guidance | Update 2,500 | Update 3,500 | Mean gap | Continue gap | Turn gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 64.200% | 64.988% | +0.788 | +0.910 | +0.665 |
| Steps 1–8 | 63.903% | 64.622% | +0.719 | +0.877 | +0.562 |
| Steps 9–48 | 65.533% | 65.720% | +0.187 | +0.378 | −0.004 |
| Steps 1–48 | 65.211% | 65.366% | +0.155 | +0.372 | −0.063 |

Guiding the suffix alone reduced the gap by 0.601 points. Guiding
the prefix alone reduced it by 0.068. The interaction was +0.036
points. The suffix has five times as many steps as the prefix.
The result cannot establish that the command fork itself is special.
A matched comparison would guide eight steps at a time at different
positions. The gap on Turn alone crossed zero under full guidance.

The primary effect was positive for seven families and negative
for five. The median family effect was +0.282 points. Leaving out
one family gave means from +0.378 to +0.781. The signs describe
this panel and one training seed. The intervention changes the input
to the routing network under fixed weights. It cannot explain how
the weights changed during training or predict a retraining result.

**Exploratory check.** Scenes 50, 54 and 99 contributed unusually
large effects. All 66 two-family omissions retained a positive mean.
Of 220 three-family omissions, removing precisely those three scenes
gave the only negative mean, −0.118 points. The remaining families
would give a different answer. These subsets overlap and were
examined after seeing the data.

### Verification

Committed [the protocol](https://github.com/MrScripty/Tuldok/commit/2e2299814871bb8e6fb1e82311c31ac6ca5e91a4)
before implementing guidance. We tested the reader at 3d36ffd2 on
a restore of the [S6](s6-plume-retention.md) training history using
a private PostgreSQL 16 database and the original trusted trainer. The first source comparison looked one
directory too deep. Both source files matched at the restored project
root. Verified the retained S8 scores before adding the intervention.

* The [independent replay](s9_check.py) shared checkpoint loading
  and the pointwise neural network. It built the inputs and periodic
  neighbor indices separately and recomputed all four paths from
  scratch. All 192 endpoint errors matched exactly. Rechecking the
  published data reproduced the report. These are repeated calculations
  on the same checkpoints.
* Ordinary scores and viewer matched byte for byte with and without
  guidance, both alone and with mass and error budgets enabled.
  Guidance produced the same routing.json either way. The project
  run list stayed identical. The simulator's validation arrays matched
  the original dataset. No training or test scoring ran on the restore.
* At each selected checkpoint the ordinary free and teacher evaluations
  take 48 network calls each. Reusing the teacher weights adds only
  the 40 calls after releasing the guided prefix. With four checkpoints
  that is 464 calls total versus 384 without guidance, excluding the
  optional budgets. The density-sensitive test counted the 48 teacher
  and 40 extra calls.
* On an Intel Core Ultra 9 275HX, the original, revised default and
  guided diagnostics took 34.49, 29.84 and 22.84 seconds elapsed
  and 15.70, 15.41 and 16.31 user CPU seconds. These are single
  invocations on a shared host with changing load. The combined
  diagnostic with both budgets took 17.89 seconds and peaked at
  844,336 KiB RSS. An earlier guided run before adding absolute means
  to the report took 71.67 seconds. No speed conclusion follows.
* All 27 CPU plume tests passed, including the managed quick pilot,
  direct execution and reuse. The final reporting changes passed
  the three focused intervention tests again. Ruff passed.

### Repeat on the trusted restore

Follow [S7](s7-plume-mass.md#reproduce) to verify and restore S6
and prepare the original trainer with the current diagnosis files.
Use a fresh output directory, the original pinned runtime, and the
same private settings as the restore. Run at the repository root.
The [example](../../../examples/plume-world/README.md#test-whether-prediction-errors-change-subsequent-routing)
describes what the output fields mean.

```sh
export PYTHONPATH="$old:$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
taskset -c 4 "$PINNED" "$old/diagnose.py" "$STUDY" 9dbf8d65 "$OUT" --feedback
taskset -c 4 "$PINNED" "$plan/s9_check.py" "$STUDY" "$OUT/routing.json"
python -m unittest test_tuldok_plume_world
```

The private plume-routing-2026-12-31 folder under Tuldok Research
retains the full derived reports, comparison viewers, restore
receipts, repeated checks and logs. The original training study
remains in its S6 backup.
