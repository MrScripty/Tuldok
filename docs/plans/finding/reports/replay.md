# Time to resume a comparison from Git

All six fresh recipients explained the decision before rebuilding,
reproduced the original comparisons and tested a new idea on validation.
Median elapsed time through replay fell on both tasks under the
[registered diagnostic](../recipient-repeat.md). Only one digit
recipient reached replay faster than the earlier recipient for that author.
The [full comparison](candidate.md) still misses both timing gates.

| Median seconds | Earlier replay | New replay | Earlier recipient active | New recipient active |
| --- | ---: | ---: | ---: | ---: |
| Digits | 57.74 | 53.34 | 124.25 | 122.49 |
| Lab | 197.83 | 174.42 | 277.80 | 224.23 |

Replay includes reading, explanation, setup within the session,
execution and scientific checks. Active includes the follow-up through
handoff. Both exclude private provisioning. The improvement in median
recipient activity was 1.4% for digits and 19.3% for Lab. These are
three pairs per task. Different agents, follow-ups, attendance during
compilation, background tests and cache state limit attribution.
Keep author costs and earlier failures on their original cohorts.

## All attempts

Use Tuldok d06b62a9, the original registered CPU environments and
the author tips in [candidate](candidate.md), with a local commit adding
the receipt and an instruction in HANDOFF.md. In row order these were
7fec1b0, 6477628, 3e0d15e, fa6aef1af, c2973e341 and 14bfcc570.
No interpreter or library change. Add setup and finish for total
elapsed. The two earlier columns cite the same author's prior recipient.
Timed and CPU are seconds of instrumented commands, some during other
work. KiB is maximum process RSS. Python and JSON count added non-test
script and definition lines. Work bytes exclude Git. Products are
private store bytes. Retained compute records include failed commands.

| Trial | Tip | Setup | Explain | Earlier replay | Replay | Earlier finish | Finish | Active | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed commands |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| pd1x | 4a81d9e923 | 1.42 | 19.60 | 57.74 | 66.70 | 124.25 | 146.64 | 146.64 | 9.99 | 7.93 | 47240 | 47 | 32 | 17217 | 47330 | – |
| pd2x | acafa2f657 | 1.43 | 30.49 | 77.39 | 53.34 | 148.44 | 122.49 | 122.49 | 8.84 | 6.67 | 47304 | 37 | 33 | 18570 | 52727 | – |
| pd3x | 300372f69c | 1.41 | 16.31 | 52.86 | 53.31 | 104.00 | 118.26 | 118.26 | 8.99 | 6.66 | 47356 | 39 | 33 | 21171 | 60385 | – |
| pl1x | bf6e59ea4b | 1.89 | 39.33 | 173.65 | 152.97 | 230.79 | 261.41 | 224.23 | 115.96 | 193.30 | 599084 | 68 | 39 | 30282594 | 217467715 | – |
| pl2x | 74d2d15068 | 3.42 | 37.90 | 197.83 | 188.58 | 277.80 | 312.91 | 248.91 | 128.20 | 203.34 | 601884 | 69 | 29 | 30323067 | 247743528 | – |
| pl3x | 6c044fe100 | 1.92 | 39.76 | 243.37 | 174.42 | 366.02 | 270.85 | 210.58 | 128.40 | 205.36 | 601772 | 41 | 25 | 30296934 | 247736964 | – |

Raw replay ranges were 53.31–66.70 and 152.97–188.58 seconds.
Active ranges were 118.26–146.64 and 210.58–248.91. No unattended
intervals for digits. For Lab subtract 37.18, 64 and 60.28 seconds.
The first and second recipients each had two waits. For the second,
use the narrower written intervals excluding a supervisor exchange
inside the outer wait marks. Earlier Lab recipients subtracted 22.72,
zero and zero seconds. Lab median total recipient time before subtracting
waits fell only 6.94 seconds. No preference data or per-agent token
counts. Some standard lookup pagination calls needed correction.
No manual scientific help. Preserve the first reported author attempts,
including the sleep interruption, separately.

Receipt generation took 0.59, 0.59, 0.64, 2.36, 1.97 and 2.06 seconds.
Receipts were 1,125, 1,386, 1,125, 1,152, 2,845 and 2,845 bytes.
The coordinator generated them and wrote the common instructions.
This work is additional overhead. The second Lab author had built
validation with scratch. Evidence refused that checkout after 3.51 s.
Use the independent committed repeat at 4a4ee8074f as its producer.
The raw benchmark files differed by revision and publication time.
Check the [comparison contract](../../../contracts/project-folder.md#portable-comparison).
All nine decoded result files agreed after omitting just those
two fields. The local integrity checks still cover the complete files.

## What changed

The [public workflow](../../../agent-quickstart.md#hand-off-a-deterministic-comparison)
selects validation by default, checks input identity across Git checkouts
and lists local files with their digests. It uses the existing planner,
committed recovery and review permissions. The receipt cannot authorize
a run. Two Lab recipients observed the combined plan ordering frozen
final ahead of validation. The third ran validation separately first.
All were unchanged replays. Use separate invocations if panel order
matters. The validation list supplies a starting point for a new variant.
Editing and scientific checks still take place in project code.

The digit builds took 2.33–2.35 seconds each. The independent matrix
calculation confirmed all 1,077 rows per recipient. Final stayed at
339/357, up 39 over centroid with no losses. Inverse distance and
inverse squared distance each lost one correct validation prediction.
Three votes prevented three errors without losses relative to five.
The motivating examples are in that panel. Use fresh data for confirmation.

Lab build commands took 98.49 and 107.40 seconds for combined replay
and 100.45 plus 9.02 for the separated panels. Even the first original
stage alone previously took 108.23, 115.02 and 110.81 seconds for
the respective authors' recipients. The amount of work in these
commands differs. The analytic audit confirmed all 360 values per
recipient. Each matched the corresponding author exactly. All eight
gaps narrowed and none reached .001. New validation work found the
axial 1% crossing at step nine. At harmonic three the time error
reached 54.42% versus spatial 9.89%, reversing the gain. One weak
oblique control needed the registered absolute fallback. A separate
spatial correction improved two axial cases but both still missed 1%
and five other cases worsened. No new final scoring.

## Export and regression checks

The updated digit history bundle at 0603d48 is 15,441 bytes.
The Lab snapshot of d323f3db9 at 2ef6603ae is 9,174,220 bytes.
Both bundles verified and cloned to identical Git trees. The Lab
snapshot omits cited history. Its inventory warns about 81 historical
project paths and 66 summaries with missing source revisions. Keep
full local Lab history for work on the earlier shear claims.
A new digit store ran three jobs for validation, one for the explicit
final replay and zero on repeat. In Lab the first draft declared the
evaluation generation on the training-bank step. Folder validation
rejected the mismatch. After correcting the label, only validation ran
on each of two existing private stores. The second store used the
exported snapshot. All seven named outputs matched and the next plan
had zero jobs. Assessment matched all 1,782 statistics. These updated
examples supplement the earlier [clean exports](walkthrough.md).

All 46 focused service, Python and replay tests passed. A broader
development check passed 109 of 110 and the committed replay, folder
and agent snapshot check passed 89 of 90. Both skipped the optional
MCP transport test. The isolated official MCP runtime was unavailable
offline. Checks overlap. Eight digit and eight Lab example tests passed.
Four scoring tests passed and the original six complete pairs retained
their exact scores. No full author repeat on this revision.
