# Reuse an inspected comparison

**Three authors transferred their inspected tables on the first
attempt.** They entered the comparison mapping, control rules and
display choices once. All three generated notes traveled unchanged.
Three different readers explained the finding before building, matched
both files, challenged the claim and repeated with zero jobs. The
[previous Digits author](control-authors.md) had reconstructed the
mapping. The new brief explicitly requested reuse, so this result
establishes that agents can find and apply the feature given that task.

## What changed

Use [table and handoff](../../../agent-quickstart.md#pass-the-comparison-to-another-researcher)
with --save-review and --review. The [script contract](../../../contracts/script-v1.md#reuse-an-inspected-table)
covers Python and inspect-only agent calls. The
[decision](../../../decisions/project-study-handoff.md#carry-a-reviewed-table-into-a-study)
explains how case notes and study tables now share verification of
the chosen runs. Ordinary previews still accept exploratory results.
Explicit review checks the committed products and dependencies. It
returns one page and a private choice. Handoff checks that choice
against current evidence. A replacement producer fails even when the
replacement bytes match. No review approves work.

## Repeat the exercise

Use the [registered transfer](../plan.md#transfer-checks),
[one-row repeat](../plan.md#inspect-a-single-example) and
[previous setup](control-authors.md#repeat-the-exercise). Start
with Digits a71863e or Lab dc7da34c2. Give a fresh GPT-6.2 Sol Low
author the [brief](../control-author.md), public guide and the
instruction to transfer their inspected table without re-entering
the mapping. Record how they did it and any failure. Give a fresh
Sol Low [reader](../control-recipient.md) the verified export,
installed runtime and relocated input. For the Lab snapshot also
supply the relative path of the new note. Do not give them the
review file or conversation. Give each participant 600 seconds,
one numerical thread and 60 seconds per job. Use 420c07ba for the
first two pairs and fb0319bc for the repeat.

| Project | Author note commit | Recipient HEAD | Bundle bytes | Author runs | Recipient runs |
| --- | --- | --- | ---: | --- | --- |
| Digits | 39c643f | 39c643f | 25,218 | e24a6f3, f2bc629, 12e0381 | 49082cd, a144019, 33086d5 |
| Lab | 49e54380a | 4b79a9e70 | 9,277,187 | c814f36, 1ebd677 | 4c3c470, 25ee9f4 |
| Digits repeat | c67059e | c67059e | 25,210 | 1783b66, bc92c0e, b34dbe6 | b0f44dd, 0ab4c81, 2c36c22 |

Digits runs are data, baseline and validation. Lab runs are validation
and correction. Only these jobs ran. The Git trees matched and each
note was the only addition. The original Lab decision stayed intact.
The Lab snapshot omits history, so the coordinator compared source
revisions and producer IDs against the author repository. Digits
traveled with history. The exercise commits are local alternatives.
Keep the [existing candidate exports](controls.md#exports-and-compatibility)
for review.

I independently recomputed each private checksum from the delivered
receipt and decoded view, including controls. All three matched
the authors' files. The ordered choices were 618, 852 and 618 bytes
respectively with owner-only read and write permissions. They
contained no rows, machine paths or settings. The preceding client
93929b98 replayed all six checkouts with identical tables and controls.
Recipients needed no private review data.

## Observations

| Participant | Setup s | Built or explained s | Drafted or reproduced s | Finish s | Build command s | Timed commands s | CPU s | Product bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits author | 1.58 | 15.85 | 46.54 | 65.10 | 1.74 | 6.73 | 6.03 | 141,474 |
| Digits recipient | 1.42 | 24.71 | 34.26 | 49.02 | 4.47 | 6.49 | 3.32 | 107,057 |
| Lab author | 1.61 | 24.50 | 37.94 | 53.90 | 4.53 | 11.53 | 10.44 | 60,731,851 |
| Lab recipient | 1.91 | 18.93 | 43.66 | 44.34 | 4.29 | 8.98 | 8.10 | 30,373,337 |
| Digits repeat author | 1.35 | 11.58 | 32.93 | 66.60 | 1.81 | 7.17 | 6.34 | 141,471 |
| Digits repeat recipient | 1.65 | 20.65 | 26.43 | 42.85 | 1.90 | 3.69 | 3.11 | 106,990 |

Setup covers clone, profile, database and input relocation with
installed tools. Other milestones are elapsed seconds from starting
the brief. Build command time is part of timed commands and elapsed
time. CPU is timed user plus system seconds. Product bytes are
apparent sizes after local verification, including desktop checks
on the first two recipients. Sessions and tests overlapped. No
standalone arm, isolated active time, token totals or preference
measurement. The examples supplied closely related control rules.
The result leaves the registered timing decisions unchanged.

* Digits tried --limit 1 on two inspections. Both failed at parsing.
  With jq unavailable, the author used ordinary text tools on JSON.
  I repeated both failures on the same runs. After the fix the same
  calls returned the headers and exactly the first row. Response
  sizes fell from 1,946 and 2,194 bytes for the default pages to
  824 and 863. Counts, hashes and run IDs were unchanged. This
  measures response size only. Whole-file checks still run.
* The repeat author independently used the one-row preview. Like
  the [earlier author](control-authors.md#observations), they tried
  the intermediate study checksum for an optional local check.
  They recovered after an unavailable python alias and an incorrect
  JSON key, using python3 and study.checksum. The two Digits readers
  reported no wrong turns. One used the code to confirm the data
  digest and noticed that the original diagnostic case differs from
  both losses.
* Lab included the validation report in the initial table review.
  Its author retried a control documentation lookup. A broad Git
  listing truncated the reader's first output. The reader scoped
  the lookup to the supplied file. No Tuldok command failed in Lab.
  All authors repeated at least one target between plan and build.
  No participant needed live help.

## Scientific checks

Both Digits deliveries matched the standalone CSVs byte for byte.
All 360 paired rows agreed on majority and centroid, with 34 and
333 correct. Five neighbors got 349 correct, gaining 18 and losing
two. Both readers found true 8 predicted as 1 on cases 1279 and
1409. They proposed a writer-disjoint comparison or examining
training neighbors for both losses. Writer IDs are absent. The
reserved final evaluation remained untouched.

Lab matched the report and all 108 audited values. The 12 error
pairs agreed with the published table. Maximum discrete relative
error was 6.868e-14 with no absolute fallback, and the smallest
reference norm was 0.02214. Both short axial cases improved at 64
steps but grid 38 short oblique error rose from 0.0260% to 0.2625%.
The reader rejected the prediction and proposed testing mixed terms
on fresh cases. These are reproductions of existing observations.

## Regression evidence

The initial numeric test added an out-of-date prerequisite and hit
the expected refusal. I retained that refusal and rebuilt the test
prerequisite. The next assertion queried producer IDs on a file-only
response. Requesting the saved view exposed the intended IDs. The
corrected suite passed 80 tests. With smaller pages it passed 81.
Ten JavaScript tests and both desktop study checks passed. The
desktop showed the same controls and rows at desktop width and
fit the narrow panel. No build requests arose from inspection.
All 594 shear, 234 transfer, 3,186 wave, 1,782 equal-duration and
12 text comparisons remained unchanged at existing tolerances.

The [summary check](../plan.md#check-the-displayed-decision) now
prints a command using the selected note's complete checksum.
I ran the printed command in all six profiles. Tables and original
producer IDs agreed with file replay and all run lists stayed
unchanged. A changed note was refused in a separate test. Unaided
use of this shortcut remains unmeasured.

## Remaining repetition

All three authors specified the target again after planning.
The interactive CLI can already display a plan for confirmation
during build. With separate calls, the local build constructs a
fresh plan from a new list of targets. The Python workspace request
instead accepts a prior plan and checks its review ID for changes.
See [plan ownership](../../../decisions/project-plan-review.md).
Preserving that choice for noninteractive local users is the next
experiment. A prior preview alone must never grant approval.
