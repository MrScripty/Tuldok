# G43 · Budget a repeat evaluation

## Protocol fixed before collecting new observations

A researcher has a finished steering benchmark, an hour and two
CPU workers. How long would one complete repeat take, how many
would fit and how much output would each write? The command timeout
is a safety limit. Training throughput cannot answer this question.

Use the two independently restored Steering cues histories. Freeze
both forecasts before launching either repeat. For each pilot, order
the 64 successful evaluations by the saved subject list. Take elapsed
microseconds from recorded start to finish. Sum the larger duration
in each adjacent pair because the foreground scheduler waits for both.
Sum recorded output bytes across subjects. Divide 3,600 seconds by
the projected duration and round down for whole repeats.

Change only a comment in the evaluator in each disposable copy.
Review both plans. Reuse all 64 original fits and launch only the
64 evaluations, with two workers, sequentially across copies, CUDA
hidden, one math thread per process and the same four allowed CPUs.
Keep both trials including any misses. Compare with wall time from
first start to last finish, including gaps, and total output bytes.
For each trial require absolute error divided by actual at most
25% for time and 5% for bytes. Check the forecasts independently
with SQL, verify backups and compare every score with the pilot.

These are workload-specific checks on one machine. They cannot
establish prediction intervals, speedup from changing worker count,
or accuracy on different workloads. Output excludes database,
backup and temporary space. An estimate never authorizes a build.

## First results and follow-up protocol

The first two forecasts missed high by 38.84% and 23.24%. Both
predicted output bytes exactly. The first pilot's slowest group
took 16.86 seconds against a median of 4.00. The second pilot's
slowest took 6.18 against 4.21. Slower individual commands and
different system load are plausible contributors. Tests ran during
both repeats, and backup and verification work overlapped the second.
These observations cannot identify the cause.

Repeat once more per copy using the newest complete panel as
the only pilot. Keep the estimator, scoring criteria, worker count
and machine fixed. Save both CLI forecasts and independently check
them against the SQL calculation before starting either evaluation.
Defer our tests and backups until both builds finish. External load
remains uncontrolled. Recheck every score and both backups. Report
separately as a follow-up chosen after seeing the first two errors.
Do not replace the first results or treat this as a controlled
comparison of recent versus older pilots.

## Measurements on 1 January 2027

| Pilot and copy | Forecast (s) | Actual (s) | Error vs actual | Repeats per hour forecast | Time check |
| --- | ---: | ---: | ---: | ---: | --- |
| Original study | 153.537 | 110.584 | +38.84% | 23 | Miss |
| Original replay | 136.893 | 111.083 | +23.24% | 26 | Pass |
| Newest study | 108.551 | 95.056 | +14.20% | 33 | Pass |
| Newest replay | 108.994 | 98.846 | +10.27% | 33 | Pass |

Every forecast was high. The newest pilots produced smaller errors
on this machine. They were also closer in time to the measurements
and we changed the timing of other work. The experiment cannot
separate those effects. **The initial timing criterion failed.**
All four output predictions matched exactly at 14,652,028 bytes.
The size of a different workload's results can vary across repeats.

The [measurements](g43-results.json) include plan and example run
IDs, revisions, start-to-finish spans and each pair's longer duration
in microseconds. Sum those pilot durations and divide by one million
to reproduce the forecast. For the signed relative error divide
forecast minus actual by the actual span.

## Reproduction and checks

Use a private restoration of each complete
[Steering cues](https://github.com/MrScripty/Tuldok/pull/697)
study. The first two forecasts were frozen by an independent SQL
query before launching the jobs. The command reproduced them after
the builds. For the follow-up at ec259cd0, both CLI forecasts
matched SQL before launching either job. Rereading each pilot
after the build produced a byte-identical forecast.

```sh
tu budget PROJECT PILOT_RUN --evaluation-jobs 2 --hours 1 --json
# Commit only a comment in code/cues_eval.py and check the proposed work.
tu plan PROJECT benchmarks/cues --save-review REVIEW --json
tu build PROJECT --review REVIEW --evaluation-jobs 2 --yes --json
tu budget PROJECT PILOT_RUN --evaluation-jobs 2 --hours 1 --actual NEW_RUN --json
```

Use a run from the new evaluation for NEW_RUN. Review must show only
one benchmark to build, 64 reused fits, 64 subjects and zero GPU
steps. The two copies used PostgreSQL 16, Python 3.12, CPU PyTorch
2.14.0, logical CPUs 4, 6, 8 and 10, a 4 GiB scope and no swap in
that scope. Each build reused all fits and left zero pending builds.
All 256 evaluations matched the original verifier records after
excluding the new evaluation IDs. Both cross-copy summaries matched
the original byte for byte. Each verified backup contained 768
products after the initial repeat and 832 after the follow-up.
The private archive is evaluation-pace-2027-01-01.

The evaluation budget, existing work budget, calibration, entry guide
and database-free CLI checks passed 56 tests. The four evaluation
tests passed again after tightening saved definition checks.
Keep GPU accuracy, longer workloads and changing worker counts open.
