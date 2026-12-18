# First validation result and handoff

The first validation result is quicker on Lab. Digit startup and active
effort on both tasks miss the [registered criteria](../brief.md).
Use [standalone and starting digit measurements](digits.md) and
[Lab measurements](lab.md) for the original samples and setup.
Retain the [earlier candidate and sleep interruption](candidate.md)
and [separate recipient comparison](replay.md) without pooling them.

## What was compared

Tuldok 2ec8ded3 includes the trial interface at aebabd42 and the
predeclared operation clock. Same CPU workstation, one numerical thread,
two Cargo jobs per participant, compatible installed runtimes and
offline caches. No installation step changed. Each author started from
3c37ebb or 7c02c8c5. Each recipient received a local Git clone of
that author's tip with a private profile and no products. The digit
view at a71863e was developed separately and never supplied to these
participants. No human intervention. Local engineering instructions,
their paging retries, help and reading time count. No token or dollar
measurements per participant. Shared host load, warm caches, concurrent
trials, verification work, timing granularity and three observations
per task limit attribution. These are repeated engineering comparisons,
not estimates of a general speedup.

All times in seconds. See [table conventions](digits.md#how-to-read-the-observations).
Marks are cumulative from start, after setup. Total includes both setups
and both sessions, excluding the gap between participants. Timed covers
wrapped commands only. Short synchronous commands and uncertain waits
remain charged to active effort. Timed columns overlap with elapsed time.
JSON counts added project definition lines, including generated lines.
Handoff receipts and test code are extra. The stores exclude PostgreSQL.

## Digits

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1v | 2fd3fffea2 | 1.61 | 77.32 | 86.55 | 89.85 | 97.23 | 201.32 | 14.03 | 12.26 | 47036 | 97 | 112 | 13510 | 46370 | resume_validation,resume_final |
| d2v | 01b9e90377 | 1.74 | 66.17 | 85.64 | 93.62 | 93.82 | 180.37 | 16.94 | 15.00 | 52604 | 100 | 112 | 13040 | 45861 | – |
| d3v | c2fca49ee2 | 1.46 | 69.47 | 83.82 | 87.11 | 92.89 | 196.67 | 16.99 | 13.07 | 47124 | 90 | 112 | 12419 | 44509 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1v | b905ddfe8b | 2.29 | 39.49 | 71.52 | 163.97 | 20.55 | 18.11 | 46820 | 34 | 32 | 16964 | 52058 | – |
| pd2v | e28978db06 | 1.86 | 37.87 | 84.10 | 171.11 | 16.36 | 14.52 | 46872 | 39 | 32 | 16899 | 54914 | – |
| pd3v | e5bbac6b27 | 2.00 | 15.80 | 74.32 | 163.34 | 18.38 | 16.33 | 46740 | 47 | 32 | 17184 | 52238 | – |


Pairs used 287.98, 285.32 and 290.54 active seconds. No unattended
deductions. Total times were 369.19, 355.08 and 363.47. Median total was
247.37 standalone, 297.95 starting Tuldok and 363.47 here. Median
combined timed CPU was 3.74, 14.26 and 29.52 respectively.

All three authors found trial. First help calls came at 30.51, 31.62
and 40.26. Baseline calls took 2.21, 2.39 and 2.05. First standards
calls alone were reported as about 16, 10 and 8.5 seconds. Keep these
in the comparison. Diagnosis through recovery took 7.38, 0.19 and
5.78. Marks include different amounts of investigation. Two resume
calls correctly refused staged files on d1v and succeeded after commit.
A one-line training sample closed a gzip pipe on d2v. All tests
passed. Some standards responses needed corrected pagination.

Every label, case and prediction matched a separate matrix calculation.
The three recipients explained before rebuilding and reproduced each
original table byte for byte. The registered final count remained
339/357 versus centroid 300 and majority 37. The validation follow-ups
also matched independent predictions on all 360 cases in both scratch
and committed runs. Rank weighting gained two and lost one, three votes
gained three and lost none, and inverse distance lost one without gains.
All three preserved the original five-vote comparison. None is a fresh
confirmatory finding. No undeclared data or author conversation required.

## Lab

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1v | 05ecc4d2e6 | 2.10 | 202.51 | 210.74 | 214.04 | 224.27 | 345.74 | 177.22 | 272.83 | 602860 | 99 | 155 | 30270272 | 217440009 | – |
| l2v | 888afc6099 | 1.89 | 207.17 | 214.76 | 218.26 | 228.45 | 360.89 | 168.51 | 264.21 | 601548 | 137 | 152 | 30273275 | 217438158 | – |
| l3v | f02153a424 | 1.81 | 193.11 | 201.35 | 205.44 | 215.07 | 336.93 | 174.70 | 268.36 | 603480 | 102 | 155 | 30270285 | 247640604 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1v | 79f23186d7 | 4.18 | 38.10 | 225.88 | 336.19 | 153.87 | 219.95 | 596124 | 45 | 52 | 30283910 | 217461187 | – |
| pl2v | 452dcc267c | 2.95 | 40.17 | 210.23 | 310.31 | 171.12 | 231.59 | 601656 | 54 | 56 | 30287148 | 217460274 | – |
| pl3v | 6aca4233d1 | 2.92 | 37.35 | 220.84 | 336.61 | 180.53 | 242.13 | 601356 | 34 | 52 | 30281253 | 217471382 | – |


Pairs used 412.52, 404.16 and 423.58 active seconds. Total times were
688.21, 676.05 and 678.27. Median total was 447.12 standalone, 652.86
starting Tuldok and 678.27 here. Median combined timed CPU was 392.41,
624.22 and 495.80 respectively. No post-baseline author deductions.
Recipient waits were 66.90, 59.88 and 56.85 s. The first participant
timed 30.0 and 36.9 seconds blocked inside two longer intervals.
Only the blocked durations count as unattended. The second monitored
a short poll, which remains charged. The third reported three waits.
The second and third recipients built both validation stages together
and marked them after inspecting the results.

Each author started the native prerequisites and worked on the study
during compilation. Fits and recorder took 133.91, 128.11 and 124.50
seconds. The previous candidate took 183.55, 193.98 and 190.53.
Much of the observed startup reduction is compatible with changed
compilation time alone. Do not attribute the difference to the interface.
All three used trial. The first validation calls took 8.12, 8.25
and 7.83 seconds. Diagnosis through recovery took 10.23, 10.19 and
9.63. No recorder retry. An incorrect quoted log path, absent namespace
initializer and missing jq required local inspection or Python.
The 81 earlier definition warnings remain outside this comparison.

I compared each author's 360 error and norm observations with
independent single-mode calculations using absolute 1e-12 and relative
1e-6 tolerances. Every recipient matched all original files by SHA256.
All eight directional gain gaps narrowed. None met .001. Four short
axial half-step cases missed the time-fit limit of 1%. No undeclared
scientific inputs. No new reserved cases were used for changes.

The first recipient's validation correction improved three errors
out of eight and left all three time-fit misses. The second found
the short axial time fit crossed 1% on steps four and nine while
reference norms were still 34.05 and 32.21. The third reduced its
error from 7.14% to 4.94% with 128 steps at fixed duration. The
spatial fit reached 3.78%, reversing the gain. This is a limitation
on extrapolation beyond the registered panel. A wrong module path,
standards paging retries and an untimed refused plan --scratch flag
were recorded. The last recipient corrected the flag after reading
help. No failed experiments or recipient assistance after launch.

## Decision

All six fresh pairs completed. The sleep-interrupted cohort in the
earlier comparison retains its original failure charges. Only Lab
startup met its timing gate in this repeat.

| Seconds | Standalone median | Starting median | Current median [range] | Ceiling |
| --- | ---: | ---: | ---: | ---: |
| Digits first | 52.34 | 80.77 | 69.47 [66.17–77.32] | 62.81 |
| Digits second | 65.83 | 103.55 | 85.64 [83.82–86.55] | — |
| Digits active | 191.99 | 217.15 | 287.98 [285.32–290.54] | 144.00 |
| Lab first | 176.98 | 310.03 | 202.51 [193.11–207.17] | 212.38 |
| Lab second | 177.29 | 317.24 | 210.74 [201.35–214.76] | — |
| Lab active | 254.55 | 315.60 | 412.52 [404.16–423.58] | 190.91 |

**Next improvement to test.** Generate a reviewable handoff from
the successful comparison. Include the exact checked inputs, commands,
run IDs, validation-only replay and a place for the author to explain
the decision, limitations and proposed change. Leave the scientific
judgment with the author and require explicit approval before execution.
Measure time from recovery to handoff, replay and validation extension
separately against the unchanged end-to-end criteria.

The median author interval from recovery to finish grew from 74.74
to 103.78 seconds for digits and 54.52 to 121.86 for Lab versus
standalone. The recipient interval from replay to finish grew from
46.75 to 89.02 and 67.20 to 110.31. These include tests, scientific
work and writing. They bound possible savings. They do not isolate
documentation cost. Even eliminating the entire author interval
would leave the median recipient alone above both active ceilings.
Reducing manual reconstruction is worth testing. There is no evidence
yet that one feature can deliver the full 25% advantage.
