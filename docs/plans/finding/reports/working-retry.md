# Retry a failed Lab evaluator from working files

[Registered checks ab9b1080 and 443e0ccc](../plan.md#check-prerequisites-on-a-working-file-retry) · [Original Lab attempt](panel-repeat.md) · [Decision](../../../decisions/project-plan-review.md#decide-working-file-reuse-before-approval)

**One edited evaluator needed one benchmark step.** The retry kept
the recorder, dataset and both fitted models. All 36 validation
values matched the previous corrected attempt exactly. No new
final cases were used. This diagnostic leaves the measured author
and recipient results unchanged.

## What happened

In l3c41 the recorder ran three times in 70.4, 68.2 and 68.7 seconds.
The evaluator had required a snapshot identifier that only a committed
build can supply. Correcting that lookup still caused an exploratory
retry to compile the recorder again. The planner received the choice
of working files too late and lacked evidence for reusing the inputs.

At f9ccd47e the planner knows that choice before checking
dependencies. It captures command inputs once per reference for
that inspection. Review and execution share the same evidence.
A different mode or a relevant edit invalidates approval. Changing
the evaluator leaves its inputs alone. Undeclared files or edits
reverted between checks can escape observation. Exploratory results
still require a rebuild from Git for committed recovery.

## Reproduce the diagnostic

Use [the private profile harness](../prepare.sh) on the third author's
local Lab repository at ea949488d with the installed CPU environment,
locked offline Cargo wrapper and a fresh product store. The participant
checkout and run directories remain local. For a self-contained
fixture use [the working-file tests](../../../../tests/test_tuldok_project_working_retry.py).

In the disposable checkout change the optional snapshot lookup in
surrogate/experiments/equal_duration.py from
`os.environ.get('TULDOK_SNAPSHOT_COMMIT', '')` to
`os.environ['TULDOK_SNAPSHOT_COMMIT']`. Connect lab-cpu to the installed
interpreter. Use the following commands in that profile. Expect the
first build to fail at the lookup. Restore only the evaluator edit.

```sh
p=projects/surrogate-lab
target=benchmarks/duration-baseline
tu plan "$p" "$target" --scratch --json
tu build "$p" "$target" --scratch --yes
tu runs "$p" --json
git restore --source=HEAD -- surrogate/experiments/equal_duration.py
tu plan "$p" "$target" --scratch --json
tu build "$p" "$target" --scratch --yes
tu runs "$p" --json
tu products "$p" --json
tu plan "$p" "$target" --scratch --json
tu build "$p" "$target" --scratch </dev/null
tu plan "$p" "$target" --recover --json
echo n | tu build "$p" "$target" --recover
tu runs "$p" --json
```

| Check | Result |
| --- | --- |
| First build | 73.20 s elapsed, including 69.2 s for the recorder. Time evaluator 227387a0 failed. |
| Retry | 3.04 s elapsed. One benchmark step produced three subjects. |
| Retained run IDs | Recorder 7f5f28ad, training data b5487cc0, spatial fit 4978af3b, time fit fe0db9a8. |
| Unchanged build | Zero commands. All five prior runs including the failure stayed intact. |
| Committed recovery | Five steps proposed. Declining kept all eight run records byte for byte. |

Compare the values arrays in each pair of output/values.json files.
IDs are local run prefixes. All seven successful products remained
available. These timings cover different amounts of work in one
private profile and cannot estimate median agent savings.

| Subject | Corrected l3c41 | Retry | Equal values |
| --- | --- | --- | --- |
| Time | 78256398 | b01979f2 | 12/12 |
| Spatial | ec691747 | b5bf947e | 12/12 |
| Discrete | 64a1e960 | 8dc3f14d | 12/12 |

## Review and regression checks

The [desktop check](../retry_check.py) switched by keyboard from three
committed steps to zero working-file steps and back to three. After
editing the evaluator, [the drawer](screens/working-retry.png) showed
one step. The saved request used the same review identifier as Python
and waited for approval with no new runs. The wider browser checks
covered permissions, conflict recovery, cancellation and stale review.

Initial tests exposed a full replan, approval surviving a source edit,
missing mode and environment options, and missing evidence for sweep
trials. An intermediate fix tried to encode absent numeric overrides.
The shared settings check now handles ordinary and exact values.
Tests also cover loss of an input before launch, edits during execution,
repair of one damaged subject, replacement of a reviewed sibling,
legacy evidence and a deferred worker.

The historical check matched 25 objectives with their derived counts
and all 5,808 statistics at the existing tolerances. These include
594 shear, 234 transfer, 3,186 wave, 12 text and 1,782 equal-duration
comparisons. No historical training campaign was needed.
