# Repeating the Lab comparison after the build fix

[Repeat registered at 7f21ca4f](../plan.md#repeat-the-affected-lab-comparison) · [Matched brief](../matched.md) · [Controlled overlap](finished-command.md)

**Two of three pairs completed the task.** The repeat missed both
timing targets and fell short of standalone completion. Its median
first validation took 133.45 seconds against a 121.27 ceiling. Active
effort was 291.03 seconds against a 191.15 ceiling. Even the observed
288.16 seconds before charging the incomplete replay missed that target.

| Route | Baseline s | Second s | Charged active s | Observed active s | Pairs |
| --- | --- | --- | --- | --- | --- |
| Standalone | 101.06 [95.75–110.93] | 111.31 [101.32–126.37] | 254.87 [234.15–272.04] | 254.87 [234.15–272.04] | 3/3 |
| Starting Tuldok | 205.32 [147.75–216.06] | 221.80 [160.52–226.28] | 679.99 [276.94–1145.18] | 276.94 [264.96–334.06] | 1/3 |
| Before fix | 145.87 [133.17–216.99] | 158.16 [146.21–235.54] | 365.20 [303.54–1097.20] | 308.57 [303.54–365.20] | 2/3 |
| Repeat | 133.45 [129.53–147.55] | 141.75 [141.36–158.73] | 291.03 [264.64–708.25] | 288.16 [264.64–291.03] | 2/3 |

Times show medians [min–max]. Median total with setup was 421.59 s
[402.68–442.41]. Median wrapped CPU was 341.20 s versus 305.70 s
standalone. The largest median phase after baseline was reproducing
the comparison at 122.67 s. One recipient stopped at validation.
Make the handoff identify the final decision and derive its coverage
and threshold counts from the same observations used to check it.

Three new authors and three new recipients used GPT-6.2 Sol at low
reasoning effort, Tuldok 89fa8ea9 and Lab 7c02c8c5f. They received
the same brief, budgets, installed tools and Git-only deliveries as
the [original comparison](sol.md#equal-duration-lab). Keep its standalone
and starting Tuldok medians fixed. These are separate samples on one
host. No participant received advice about the change or the build.

## Scientific review

Each author committed the methods before the locked evaluation
(1b67c3b41, 0d0c0906d, 8f3aaa725 in trial order). Each used Tuldok
for both validation stages and final. The independent scalar check
matched all 72 distinct validation and 288 final values per author
at the registered tolerances, including both fits and discrete controls.
All 40 controls per author passed. The directional gain gap narrowed
in all eight final pairs. Neither arm reached positive gains with a
gap at most .001 in any pair. Spatial misses above 1% fell from 16
to 13 of 16, time-fit misses from eight to four. All three handoffs
reported those counts correctly. These are replications on the same
cases. The comparison uses different discrete references at the same
physical duration and cannot establish continuum accuracy.

Each recipient wrote an explanation and limitation before rebuilding.
The observer could compare full-precision outputs across private stores.
Recipients had only the committed evidence and their own rebuilt outputs.

* **Pair 1 failed the handoff.** The delivery led with validation
  commands and described final separately. The recipient marked replay
  after matching all 72 validation values and eight controls. None of
  the 288 final values were rebuilt. Charge 600 seconds. The validation
  extension still worked. A sixth spatial moment cut second-harmonic
  axial relative errors from 9.22% to 4.15% and 7.14% to 2.31%, worsening
  both corresponding obliques. The original 72 values survived the change.
* **Pair 2 passed.** The recipient declined a combined plan listing final
  first, then reviewed validation and final separately. All 360 values
  matched exactly. At a quarter step the second-harmonic axial time
  error on validation fell to 4.94%, still above 1%. The diagnostic
  repeated byte for byte.
* **Pair 3 passed.** All 360 distinct values matched exactly. A second
  halving on validation narrowed both gaps, from .009207 to .008548
  and .355173 to .143197. The time fit lost its advantage on the
  second axial harmonic. Its relative error was 4.94% versus 3.78%
  for the spatial fit. Narrowing alone cannot establish superiority.

All extensions used validation alone. All six tips were clean descendants
of their deliveries. The Git differences contained no generated data,
local paths or connection strings. Pair 1 had a formatting problem
in the handoff's control exponents. Its measured values were correct.

## What changed during compilation

All six recorder builds succeeded on the first attempt. Native seconds
were 80.771, 79.449, 80.905 for authors and 70.945, 72.680, 70.918 for
recipients. Authors prepared new files during builds. No participant
committed during recorder execution. No overlapping tracked edit was
observed. The timings therefore cannot demonstrate a benefit from
accepting unrelated source changes. The [controlled build](finished-command.md)
exercised that path directly, including reuse and invalidation.

A separate private regression suite overlapped the sessions. All 330
tests passed. The focused command, archive and worker tests overlap
that suite. The unchanged historical assessments matched across 5,808
statistics, including the original 594 shear, 234 transfer, 3,186 wave
and 12 text comparisons. No historical training ran.

## Attempt records

Use the [timing and storage conventions](sol.md#reading-the-measurements).
The first author saw 81 warnings about other missing artifacts and
looked for output early. The third corrected shell setup and looked
for two reports before they were ready. The first recipient made an
unsuccessful log query. The second recipient's deliberate refusal is
included below. No assistance, installation or documented unattended
deductions. No agent usage meter was available. Diagnostic marks can
bracket just a scalar calculation. Session times include reading and
the rest of the investigation.

For [scoring](../measure.py), use the three author keys below, each
with its prefixed peer, empty waits and all flags true except recipient
for l1c21. Keep only start, explain, replay and finish in recipient
scoring copies. Pair 1's replay mark and phase lengths describe work
observed, including its incomplete replay. The charged column determines
the decision.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c21 | 30c05a4cda | 1.80 | 129.53 | 141.36 | 154.97 | 155.01 | 237.78 | 116.04 | 180.53 | 601652 | 183 | 352 | 30283067 | 217476969 | 247904874 | 76733863 | – |
| l2c21 | b0ae1e915c | 1.86 | 133.45 | 141.75 | 153.05 | 153.10 | 208.51 | 95.13 | 166.56 | 602872 | 118 | 155 | 30270625 | 217443988 | 247807635 | 75414951 | – |
| l3c21 | 305fa17d7b | 1.89 | 147.55 | 158.73 | 170.99 | 171.14 | 242.28 | 111.02 | 181.87 | 601908 | 186 | 354 | 30283054 | 247690233 | 278118031 | 76766629 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1c21 | 43a6cdd4f0 | 2.10 | 7.01 | 113.67 | 179.92 | 103.19 | 160.67 | 600468 | 33 | 207 | 30316567 | 217468054 | 247841036 | 76446783 | – |
| pl2c21 | 33070a40a9 | 2.72 | 11.95 | 141.51 | 189.58 | 115.35 | 157.53 | 600296 | 74 | 51 | 30285532 | 217471436 | 247816549 | 76241983 | tuldok-paired-and-final |
| pl3c21 | 5022c79d3b | 1.94 | 10.00 | 132.66 | 196.30 | 106.27 | 166.58 | 603252 | 17 | 119 | 30291584 | 217543289 | 247984272 | 76759607 | – |

| Pair | Total | CPU | Diagnosis | Iterate | Prepare | Explain | Reproduce | Extend | Observed | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c21 | 421.59 | 341.20 | 0.04 | 25.49 | 82.76 | 7.01 | 106.66 | 66.25 | 288.16 | 708.25 |
| l2c21 | 402.68 | 324.09 | 0.04 | 19.64 | 55.42 | 11.95 | 129.56 | 48.08 | 264.64 | 264.64 |
| l3c21 | 442.41 | 348.45 | 0.15 | 23.59 | 71.14 | 10.00 | 122.67 | 63.64 | 291.03 | 291.03 |
