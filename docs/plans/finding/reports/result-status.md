# When does a results file need saving?

[Protocol](../plan.md#result-file-status) · [Decision](../../../decisions/project-display-reads.md#reporting-unsaved-results) · [Driver](../status_cost.py)

## Finding

Project status and Results Overview both need to know which benchmarks
differ from the file last imported or saved. Each read previously
reconstructed 72 CSV files on Lab and one on digits. The service now
renders zero files on an unchanged repeat. One changed benchmark caused
one render across the next two calls. A later save updated the decision
without another display render. Saving itself always renders fresh bytes.

On Lab, the first attempt still did a separate lookup of the recorded
producer for each imported row. PostgreSQL reported 18,799 scans of
the file table for 19,096 summaries. The new query used one scan each
of summaries, files and runs with two hash joins on this database.
Other data can lead to different plans.

## First measurements

Each method ran against the same two disposable project stores on
Linux. Service construction was excluded. The first status for each
service includes populating its digests. Each cell for a repeated read
shows the median and range of five observations in milliseconds. Each
pair called status then Results Overview. Counters were read separately.
Runs were in blocks under shared load, in order from left to right.

| Study and read | c79cce7f | Reuse only | Reuse and joins |
| --- | ---: | ---: | ---: |
| Digits first status | 20.5 | 25.8 | 22.1 |
| Digits status | 19.8 [18.4–21.3] | 23.8 [19.2–26.1] | 19.5 [18.7–20.6] |
| Digits overview | 18.5 [16.5–22.3] | 22.1 [19.3–23.5] | 19.1 [18.4–21.3] |
| Lab first status | 413.0 | 558.1 | 482.6 |
| Lab status | 370.8 [366.9–494.7] | 251.0 [191.0–256.8] | 152.7 [106.6–157.8] |
| Lab overview | 373.7 [372.3–431.6] | 220.7 [195.8–260.1] | 152.5 [109.5–154.6] |

Both repeated Lab medians improved and all service answers matched.
The first Lab read cost about 70 ms more in this sample. The small
project showed little benefit. During three concurrent test suites
another comparison had larger ranges and both digit medians rose
(status 43.3 to 59.4 ms, overview 30.2 to 52.7 ms). It verified the
complete save targets including producer tokens and recorded digests
for all 73 files. These times cannot establish a productivity gain.

## Failure and recovery checks

The first regression reproduced four renders across two reads with
two files when only one was new. An initial test incorrectly attempted
to restore a fixture with an empty producer mapping. Restoring the
actual attribution fixed the test. The checks now cover a missing run,
changes in either source of producer information, an independent opener,
saved and removed rows, signed zero, null and very small numbers.
An equal-size edit with the original modification time still blocked
a save. An interruption after replacement left both the external
change and unsaved results visible. Retrying recorded the written
bytes without rewriting the file.

## Repeat

In a disposable profile set TULDOK_DATABASE_URL and TULDOK_PROJECT_HOME.
Use the same installed Python and absolute project path for both commands.
Run outside the two source trees. The second command refuses different
answers or different save targets. The driver does not write results.

```sh
driver="$candidate/docs/plans/finding/status_cost.py"
PYTHONPATH="$control" "$python" -B "$driver" "$project" > "$scratch/control.json"
PYTHONPATH="$candidate" "$python" -B "$driver" "$project" --compare "$scratch/control.json"
```

The [timer trace](../poll_cost.py) primes status as well as summary
before counting an unchanged due inspection. It found five project
opens and schema setup calls, six definition listings and six results
listings on both studies. Each opening examines the folder. Status
also checks disk changes. Counting actual CSV writer calls alongside
file_texts protects against moving the same work into a different helper.
The two short activity operations also opened the project twice and
listed both directories twice. Both avoided CSV output and product
checks. These counts exclude training and per-run progress.

## Regression evidence

The storage, CSV, Python interface and chart group passed 179 tests.
The workspace, display, service and registry group passed 118. The
four service results tests passed after adding a missing-run check.
The adoption, assessment and dependency group passed 63, including
selective rebuilds versus independent clones. The browser passed in
both themes with the folder and activity log unchanged.

## Integrated repeat

After integrating e923e343, the same driver compared against c79cce7f
and matched both responses and all save targets again. Times are in
milliseconds, with one first read and five repeated pairs per version.

| Read | Digits before | Digits after | Lab before | Lab after |
| --- | ---: | ---: | ---: | ---: |
| First status | 41.7 | 25.7 | 1440.0 | 517.3 |
| Status | 31.0 [26.3–40.2] | 27.8 [20.9–32.3] | 627.4 [483.6–669.1] | 154.9 [146.3–157.0] |
| Overview | 26.8 [21.9–39.1] | 26.3 [20.1–29.9] | 581.6 [485.0–625.2] | 156.6 [154.1–167.0] |

The large shift in the control timings between blocks makes a precise
speedup unreliable. Lab repeated reads improved in every block.
Reassessment of existing products matched 594 shear, 234 transfer,
3,186 wave, 12 text and 1,782 equal-duration statistics. The integrated
repeat passed 23 focused Python and nine adapter checks and the desktop
test with delayed evidence responses. No new agent or human trials.
