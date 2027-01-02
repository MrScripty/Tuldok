# W75 · Did the time saving depend on which clock we used?

## Before changing the reader

At 99422ccf a cost ceiling compares one metric on paired sessions.
The [steering study](https://github.com/MrScripty/Tuldok/pull/764)
timed the same blocks on two clocks. Its endpoint sums per-controller
medians over six repetitions. Averaging all repetitions, considering
144 independent sessions or joining two separate reports would change
the question or lose evidence about which readings were paired.

Extend the existing uncertainty command and Python function. With
a cost ceiling, allow the researcher to request a second, calling
thread CPU duration, specify the expected repeat count and identify
the session and repeat groups. Check all four series against one
verified capture. Require the same workload across sessions. For each
session sum the case medians for each side and clock. Report both
cost decisions and show the largest changes in the gap between
elapsed and thread medians. Keep the session as the independent
unit. Do not infer a cause or automatically discard interruptions.

Verify with a private CPU project and two independent copies of the
recorded timings, 24 controllers and six orders per copy. Compare
the baseline and each candidate within each copy separately.
Require the four elapsed and four thread results to match the original
totals within one nanosecond, all eight decisions to match at 0.95,
and the same controller and raw observation as independent arithmetic
for the largest discrepancies. Repeat from the CLI and API without
rebuilding, keep run identities and test refusals. Include the cost of
locating and verifying the readings. Compare against two ordinary
metric requests as a control for the cost of retrieval alone.
No competitive claim against external tools or general timing claim.

Check missing labels, mixed units, zero or invalid times, drift across
clocks, missing cases, partial or reused rounds, missing sessions,
mismatched revisions and limits. Require backwards compatibility of
the existing session comparisons. Use Python 3.12, PostgreSQL 16,
four logical CPUs, a 4 GiB cap, no swap and hidden CUDA devices.

## Results on 1 January 2027

At 62a3d578 the CLI and Python returned equal reports on all four
comparisons. All eight ceiling decisions matched. Totals matched
an independent sum of paired middle order statistics exactly and
agreed with the original report to within one nanosecond. Each
comparison used 24 controllers × 6 repetitions × 2 methods × 2
clocks. Each had one timing session, so none returned an interval.

| Copy | First forecast | Elapsed saving | Thread saving | Largest change in gap | One paired read, ms | Two ordinary reads, ms |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| Study | Deep | 4.20% | 6.43% | 401, +34.05 ms | 12.65 | 24.94 |
| Study | Short | −17.52% | 7.59% | 401, +291.40 ms | 17.44 | 36.96 |
| Replay | Deep | 5.60% | 5.40% | 409, −2.02 ms | 16.71 | 91.01 |
| Replay | Short | 10.22% | 9.96% | 409, −2.02 ms | 11.99 | 23.63 |

On the first copy, averaging all short-first timings gives a
7.08% elapsed saving. The original sum of per-controller medians
gives a 17.52% slowdown. These answer different questions. The
new [clock option](../../contracts/project-folder.md#paired-experimental-units)
keeps the second calculation explicit. Controller 401 had the
largest change. The largest individual gap was in repetition
three for the assigned rule and five for short-first. The source
timings cannot identify the cause of that delay.

Both reads started from the same run IDs. Each method had one
warmup followed by ten alternating pairs in a Python process.
Times include project access, lookup, verification and analysis.
The control reads two ordinary session reports, omitting case
diagnosis. It uses the default averaging and has a different
endpoint. The shared host had substantial variation. Use the
[raw timings and reports](w75-replay.jsonl) to inspect individual
readings. These are retrieval costs within Tuldok.

## Replay

Recover the trusted Steering clocks project at c4fb2808 into a
private database and home. The benchmark inputs are the original
pinned measurements in the Steering routing parent. The first
import attempt at 3123351f omitted the order label in the benchmark
declaration and Tuldok refused the results. The corrected definitions
preserve that label on both clocks. Six committed evaluations imported
the observations. The plan before and after the reads was identical
with zero rebuilds. The verified backup retained 1,166 products.
The native Map showed the parent study and all six evaluation
links at desktop and phone widths. Search for **two clocks**.

Run from a Tuldok checkout with the project database and home set.
Use Python 3.12.3, PostgreSQL 16 and assertions. The retained
[evaluation IDs](w75-runs.json) identify the two original sessions.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
plan=docs/plans/single-computer-ai-research
python "$plan/w75_replay.py" "$PROJECT" "$plan/w75-runs.json"
python -m unittest -v test_session_clocks test_tuldok_session_rates
```

The [driver](w75_replay.py) checks both sides' totals, the identity
and order of the largest raw gaps, case ranking, decisions, repeated
reads and CLI equality. The private archive paired-clocks-2027-01-01
keeps the project bundle, database backup, six scores, test and
browser logs and the original refusal. The 195 passing regression
tests include the CPU wave study, live session comparisons, matrix
and factorial analysis and CLI checks.
