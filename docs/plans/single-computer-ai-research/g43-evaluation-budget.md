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
