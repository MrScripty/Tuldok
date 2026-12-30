# G30 · How much work could I have to repeat?

## Protocol before implementation

At 603e9ac8 the measured decoder [recovery](b39-recovery.json)
spent about half a second staging the checkpoint. Repeating two
updates accounted for about four seconds between the first resumed
and first new observations. A [planned stop](r21-measured-stop.md)
can preserve all updates, but a crash can still lose work.

Use one successful, uninterrupted counted pilot with a measured
periodic checkpoint. Compare the recorded interval and explicitly
requested alternatives at a fixed work target in the CLI and Python.
Do not change the job. Report projected runtime, save cost, retained
output, rotation allowance and the maximum number of completed
updates since the preceding successful save. Count warmup from
step zero, publication failure at a due update and failure before
publishing the final model. Assume previous saves are readable and
publication blocks the next update. Do not extrapolate the duration
of warmup or treat this as the time to restart.

Check small schedules by enumerating failures at each step. Include
a final partial interval, exact multiples, no saves, missing sizes,
growth, rotation, resumed attempts and unsupported schedules.
Require the original interval to reproduce the existing forecast.
Refuse changes that move a save into the unmeasured warmup.

Run fresh seed-17 CPU pilots using the B1 profiles, CUDA hidden,
one training thread, CPU 4 and a 3 GiB limit. Use the same targets
and change only save_every from 24 to 8 for 48 decoder updates,
800 to 250 for 1,600 image updates and 600 to 200 for 1,200 plume
updates. Save each forecast before its new fit. Require exact save
counts and retained steps and identical traces, tensors and held-out
validation. Report timing and output errors against 15% and 5%,
respectively, without discarding misses. These are single observations
on a shared computer. No speed or GPU claim follows.

Repeat the changed recipes with cancellation requested after observing
at least steps 35, 1,300 and 1,050 respectively. Select the newest
valid checkpoint, continue it and compare the joined and repeated
trace, final weights and validation to uninterrupted training. Report
actual observed steps at termination and any missed cancellation.
Use isolated projects and retain the logs and products.

## Results on 30 December 2026

[All observations](g30-intervals.json) include the forecast made
before each new fit. Runtime includes fixed overhead. Error is the
estimate divided by the observation, minus one. Output means retained
bytes at completion. The rotation allowance was calculated separately.
We did not measure the instantaneous peak.

| Fit | Interval change | Saves | Kept | Forecast seconds | Actual seconds | Time error | Output error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 24 to 8 | 5 | 1 | 79.158 | 81.133 | −2.43% | −0.0001% |
| Image | 800 to 250 | 6 | 2 | 28.193 | 29.215 | −3.50% | −0.0035% |
| Plume | 600 to 200 | 5 | 2 | 21.329 | 18.546 | +15.0045% | −0.3321% |

Plume missed the time limit. Its measured saving time was 0.218 s,
above the predicted 0.140 s. The total overestimate came from the
rest of the run. The workstation was shared, with unrelated jobs and
checks active. A single run cannot explain the source of variation.
All save counts and retained steps matched. The 50,563,072 parameter
decoder retained one state at either interval. Its projected space
including rotation grew from 809 MB to 1.42 GB.

| Fit | Last complete update | Resumed from | Repeated | First observed new step | Seconds from staging |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 35 | 32 | 3 | 36 | 10.755 |
| Image | 1,314 | 1,250 | 64 | 1,323 | 3.182 |
| Plume | 1,087 | 1,000 | 87 | 1,110 | 3.540 |

These are ordinary cancellation requests. Commands and shutdown take
time. The launcher samples progress and can miss the first new step.
At the same cut points the original schedules would have required
11, 514 and 487 repeated updates. Those are arithmetic comparisons.
All three interrupted prefixes,
repeated updates and suffixes agreed with the uninterrupted traces.
Named tensors, source data and 174 validation values agreed across
both schedules and continuation. Each final plan had zero builds.

Two outer processes exited with status 143. The database recorded the
decoder continuation and evaluation as successful before collection
ended. Recovered those results from saved products and history.
Its external wall times are unavailable. The first audit expected
the decoder's snapshot field on all three trainers. The corrected
audit reads the image and plume trainers' update field.

Restored all six projects from private backups using an exported
checkout at a3cbb2dc, fresh project homes and separate databases on
the same workstation. Each active branch and revision matched. The
three forecasts reproduced exactly. The five interrupted checkpoints
passed payload verification with the selected identity intact. All
six restored projects required zero builds.

## Reproduction

Use the [B33 environment](b33-restart-progress.md) and two disposable
PostgreSQL databases. Keep projects with the same identity in separate
databases and product homes. The local checkpoint-restart-2026-12-30
archive retains the runners, reports, Git projects, backups and logs.
The protocol was committed before collecting data and rebased onto
1c1e8819 to include the joint capacity change.

1. Use scripts.benchmark_research.prepare and Workflow with engine
   tuldok for the three B1 profiles. Build benchmarks/validation and
   save the products and pilot budget. For each recipe, use the pilot
   run and its measured units with the
   [interval option](../../contracts/project-folder.md#compare-checkpoint-intervals-before-training).
   Check the CLI JSON against v1.budget. Save it before training.
2. Create a branch, edit only save_every in the recipe settings,
   commit and rebuild validation. Check the schedule against fit.json
   and the retained checkpoint directories. Compare the new budget's
   seconds and fixed_output_bytes to the saved forecast. Compare all
   trace rows, named tensors, scores and case rankings to the pilot.
3. Clone each changed branch into the second profile, connect its
   CPU interpreter and build the recipe. Request ordinary cancellation
   at the thresholds above. Review and submit a plan using
   `--continue-at RUN STEP`. Build validation. Compare the parent
   trace to the control prefix and the child to every row after STEP.
   Check the confirmation, final tensors and validation. Back up and
   recover each project into fresh storage and repeat the checks.

Run the focused regression suites with CUDA hidden, a disposable
database and PYTHONPATH set to the checkout and its tests directory.

```sh
python -m unittest test_checkpoint_intervals test_tuldok_project_work_budget \
  test_tuldok_budget_calibration test_tuldok_project_service
python -m unittest test_tuldok_project_v1 test_tuldok_project_training test_tuldok_project_continuation
node tests/browser_project_workspace_training.cjs
```

All 97 test IDs in the first group had recorded passes before the
outer process exited during the next suite. Repeated the entire second
group. 78 passed and the two remaining cases passed separately using
the [private disk fixture](plan.md#r8-linux-verification). The browser
verified both widths, including removing the single-pilot comparison
when a second pilot is added. The read-only service, Python and CLI
returned the same comparison in the focused trial.
