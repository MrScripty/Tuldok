# G49 · Where did a training-time forecast go wrong?

## Protocol

The [scheduled decoder exercise](https://github.com/MrScripty/Tuldok/pull/756)
overpredicted elapsed time by 23–114%. For its first verified run,
10.232 of 13.750 excess seconds fell outside the measured window.
At 8b35e07e an actual check separates the window from that overhead.
A compute verification shows only the overall time error in the CLI.
Can the existing reports also explain the rest of the difference?

Use the same observations and forecasting rules. Give the signed
differences for data waits, compute, unassigned time inside the window
and each named phase, with the estimated and observed seconds.
Scale non-phase durations by work units. Scale phase time by completed
occurrences including skipped terminal boundaries. For repeats use
the same median ranks and tie weights as total time. Preserve current
target checks, refusal of mismatched controls and older response readers.
Do not infer contention, GPU kernel time or causation from the split.

Require agreement within 1e-9 seconds on all three scheduled CPU
verifications, twelve single or repeated forecasts from [G9](g9-calibration.json)
and the three costed forecasts from [G7](g7-verified.json).
Report actual coverage by archive. Compare against direct calculations
including residual time, exact rank weights and both signs of error.
Require existing output fields to compare equal. Include unequal work
per step for uncounted logs, collisions between phase and category
names, a phase omitted at the target boundary and an even median with
ties. Check CLI, Python and both workspace widths with CPU-only trials,
CUDA hidden and a disposable PostgreSQL cluster. No new fit is required
to diagnose the three existing forecasts.

## What the saved measurements show

Each number is estimated minus observed seconds. The three trials
used the same declared training total on CPU. The full signed
differences are available from the [recorded windows](g49-inputs.json)
and [replay](g49_check.py).

| Batch × context | Total | Outside | Compute | Data wait | Validation | Snapshot | Other inside |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 × 96 | +13.7500 | +10.2320 | +3.0439 | +0.0395 | +0.4285 | +0.0184 | −0.0122 |
| 16 × 96 | +7.4138 | +3.9897 | +2.2398 | +0.0073 | +1.1660 | +0.0007 | +0.0104 |
| 8 × 48 | +1.0809 | +1.0851 | −0.0113 | −0.0003 | +0.0063 | +0.0010 | +0.0001 |

The largest discrepancy for each run was **outside the window**.
That includes startup, warmup and writing final weights. The archive
does not time those parts separately. On the wider batch, validation
also contributed 1.166 s. Data waits and snapshots together accounted
for less than 0.06 s in absolute error on every run. These results
give little reason to change input loading to improve these forecasts.

The second G7 forecast missed by only 45 microseconds overall. Its
outside time was 31.943 ms too high and its compute time was 31.723 ms
too low. That near match would be a poor basis for extrapolating to
a much longer run. The overhead enters once, while the compute error
can grow with the target. Repeat the same pilot and record startup,
warmup and final output times before assigning a cause.

## Verification

At b3ade41e the reader combines durations before converting to seconds.
The G48 database dump was restored to a private PostgreSQL 16 database.
Checking all three runs with the original pilot IDs, ceiling and
observed IDs reproduced every previous JSON field exactly, using
the original local project path. The inputs here keep only the
observations and predictions needed for the timing calculation.

The checker uses stored counters, counts due steps directly and
assigns weight to the middle ranks of a sorted list of total times.
For G7 and G9 it uses the repository archives. It checks 18 forecasts
including repeated predictions of the same observations. These are
ten distinct observed runs. It verifies all available historical
timing errors, each new component and the two sums. All checks passed.
This is a retrospective explanation. It leaves forecast accuracy,
GPU behavior and the causes of the observed timing changes open.

From the repository root, with the CPU environment active, run

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
python docs/plans/single-computer-ai-research/g49_check.py > timing-errors.jsonl
```

For your own study use the [budget check](../../contracts/project-folder.md#match-estimated-training-flops)
with the same pilot and observation IDs. The new measurements need
no retraining or trainer changes.

The focused CPU suite passed 53 tests on Python 3.12 including
the three new failures reproduced at 8b35e07e and the six-trial
example. Chromium with GPU disabled opened the breakdown at 390
and 1440 pixels. The previous response without a breakdown still
displayed and the read left run IDs unchanged. On an isolated
merge of d287d07d with c3ca3a7f, all 15 comparison tests passed.
The merged CLI retained the G48 matched capacity and the complete
G49 report. Logs, screenshots, original and combined reports are
in the private forecast-errors-2027-01-01 archive.
