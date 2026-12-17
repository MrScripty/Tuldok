# Independent repeats

The [registered rules](../brief.md) stand. See [digit baselines](digits.md)
and [Lab baselines](lab.md) for initial installation, equivalent briefs,
table units and standalone and starting ranges. Each candidate fixes
the main obstacle observed on its task. These measurements apply only
to the named commits. Later changes need fresh trials.

| Median seconds | Standalone | Starting | Candidate | Ceiling |
| --- | ---: | ---: | ---: | ---: |
| Digit baseline | 52.34 | 80.77 | 70.55 | 62.81 |
| Digit active through handoff | 191.99 | 217.15 | 214.18 | 144.00 |
| Lab baseline | 176.98 | 310.03 | 270.37 | 212.38 |
| Lab active through handoff | 254.55 | 315.60 | 429.41 | 190.91 |

**Both targets missed on both tasks.** Every uninterrupted cohort
completed 3/3 with the registered science. A separate interrupted cohort
completed 0/3. Full accounting below. No installation
change. Absolute mark times below are seconds from start, excluding
private setup. Add author and recipient finish and setup columns for
total elapsed excluding the gap between participants. CPU and peak RSS
cover timed subprocesses. Shared hardware, cold and warm caches,
different levels of monitoring and overlapping other tests limit
attribution. No token counts or human preference reports.

## Digits at 9c76a742

The first candidate cohort d1c, d2c, d3c encountered a host sleep after
the recovery marks. The owner confirmed the interruption. More than
70 minutes elapsed between checks. Preserve the wall budget. No finish
marks, no recipient starts. Charge 900 + 600 seconds per pair under
the original rules. The sleep gap is not measured development work.
The subsequent three independent pairs are a separate repeat. Counting
both cohorts gives 3/6 completed. Never claim a speed win from exclusions.

| Interrupted | Last committed tip | Baseline | Second | Diagnosis | Recovery | Left unfinished |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| d1c | 499c76d | 76.77 | 112.24 | 117.73 | 124.71 | Handoff staged |
| d2c | e506404 | 69.61 | 112.57 | 116.44 | 123.00 | Handoff staged |
| d3c | 8585b4f | 62.56 | 87.79 | 92.36 | 102.57 | Final unscored, diagnostic staged |

Before interruption the three authors recorded 7.97, 9.45 and 6.98 s
of timed commands, consuming 7.10, 8.45 and 6.19 CPU seconds respectively.
Peak RSS was 51,824, 46,492 and 47,084 KiB. Product stores were 29,474,
37,067 and 24,481 bytes. Setups took 2.52 and 2.17 seconds for the first
and third. The second author reused the setup log name for test output,
so the middle setup time is unknown.

The first two had exact predictions in all tables. The third reported
validation only. Retained all three checkouts without completing or
committing their work. One additional local setup per participant and
private database was required for the repeat.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1r | a17316acde | 2.14 | 83.76 | 96.06 | 96.64 | 103.74 | 155.48 | 8.75 | 7.81 | 46612 | 85 | 112 | 11025 | 29322 | – |
| d2r | cbff676349 | 1.50 | 70.55 | 77.15 | 84.05 | 84.18 | 136.29 | 3.53 | 3.21 | 46648 | 107 | 124 | 12207 | 32360 | – |
| d3r | 76e4d9d126 | 1.53 | 69.39 | 106.83 | 106.83 | 114.52 | 199.52 | 8.80 | 7.56 | 46676 | 193 | 112 | 15341 | 40514 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1r | 3d2a910cfb | 1.35 | 16.69 | 57.74 | 124.25 | 7.26 | 6.36 | 46404 | 48 | 31 | 15255 | 46218 | – |
| pd2r | 9d8ded8c3f | 1.33 | 14.38 | 77.39 | 148.44 | 9.56 | 8.53 | 46752 | 49 | 37 | 16573 | 47345 | baseline |
| pd3r | 12ba62d45d | 1.33 | 12.24 | 52.86 | 104.00 | 9.58 | 7.94 | 46408 | 43 | 33 | 19032 | 52697 | – |

First, second and active ranges were 69.39–83.76, 77.15–106.83 and
195.97–234.13 seconds. All activity charged. Timed totals omit some
CLI inspection, definition and Git work. New script registration generated
more formatted JSON lines than the earlier handwritten definitions.
Generated lines still cost review. Startup still includes instruction
discovery, writing science and tests, registration, runtime connection,
commit, plan and product lookup. A baseline job itself took under a second.
The third author used a product path after jq was unavailable. The second
recipient hit EOF on approval, reviewed and retried. Local engineering
guidance and public instructions were available. No human intervention
in scientific work. A separate clean bundle recipient hit the same EOF.

All nine author tables agreed with the independent matrix-product
reference. All peers reproduced every corresponding byte. The third peer
had to reconstruct validation hashes locally. On final, five votes beat
centroid by 39 without losses, with the same control and denominator as
before. Inverse-square and inverse-distance validation variants each
lost one correct prediction. Three votes corrected three misses and lost
none. Two motivated the change. Require fresh held-out data before
confirmation. Active author plus recipient pairs took 195.97, 214.18
and 234.13 seconds.

## Lab at 947b0c8b

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c | 4df2c393da | 4.67 | 272.15 | 278.24 | 281.50 | 288.71 | 336.18 | 208.05 | 274.72 | 600476 | 159 | 153 | 30264212 | 217432496 | – |
| l2c | 4a4ee8074f | 1.99 | 268.98 | 282.17 | 287.73 | 295.08 | 420.59 | 253.90 | 315.68 | 599640 | 191 | 149 | 30303054 | 217478232 | definitions |
| l3c | f8c407ad8c | 1.91 | 270.37 | 276.31 | 279.98 | 289.71 | 345.93 | 243.88 | 312.47 | 599972 | 177 | 187 | 30280921 | 217478446 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1c | 45c5c70b6f | 3.21 | 23.41 | 173.65 | 230.79 | 124.36 | 205.44 | 600544 | 31 | 0 | 30272337 | 187250466 | check-guard |
| pl2c | b73ec31924 | 3.34 | 18.12 | 197.83 | 277.80 | 148.63 | 235.03 | 600772 | 30 | 0 | 30312198 | 187296589 | – |
| pl3c | d1de43175c | 2.79 | 11.25 | 243.37 | 366.02 | 171.59 | 253.41 | 599348 | 90 | 58 | 30300091 | 247736868 | diagnose,handoff_table,check |

First, second and active ranges were 268.98–272.15, 276.31–282.17 and
272.09–441.58 seconds. All three recorder builds succeeded on the first
attempt in 172.6, 183.4 and 180.2 seconds, compared with three discarded
builds originally. Fits and recorder preparation together took 183.55,
193.98 and 190.53 seconds. Author stores shrank to about 217 MB each
from 374–435 MB. The recorder alone sometimes consumed the standalone
baseline median. Preflight, development and validation still added
substantial time. This rerun included a stronger offline launcher after
the [separate incident](lab.md#separate-publication-incident).
It does not isolate the checkout advice as the sole cause.

All 360 observations per author agreed with analytic expectations.
Recipients reproduced all 360 exactly, comparing their own fresh repeats
and Git's rounded summaries. I compared retained raw values separately.
All eight gaps narrowed, none reached .001 and the time fit still missed
1% on four short axial half-step cases. The second author used scratch
validation, then committed the same evaluator before final. No change
to the original observations. A failed definition helper was corrected.

The first recipient subtracted 22.72 unattended seconds. Charge all
other post-baseline waits, including the second author's 9.15 s synchronous
final wait. The first recipient intentionally exercised a refusal.
The first two investigated excess damping and identified a threshold
crossing on step nine. The third corrected an incorrect first-crossing
assumption, a syntax error and a broken output pipe. Their 128-step
validation narrowed both gaps again but reversed short axial gain.
The three pairs spent 272.09, 429.41 and 441.58
active seconds respectively. Longer recipient changes and supervision
contributed. The task permits different justified changes, so this
aggregate cannot identify a causal effect on editing speed.

## Decision

Prefer standalone for a fast question or a short sequence of variants.
Use Tuldok when a research group needs explicit approvals, durable
input and run links, recovery, case comparison and unchanged-work reuse.
The measurements support improved first results relative to starting
Tuldok, with no demonstrated productivity advantage over standalone.
The [recipient repeat](replay.md) tests one command that can
recover a reviewed comparison, verify its
published per-case evidence and produce the exact validation-only branch
point from Git. That targets the recurring cost of reconstructing product
paths, numerical checks and safe changes during handoff.
