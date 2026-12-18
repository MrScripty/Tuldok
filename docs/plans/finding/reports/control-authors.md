# Can authors hand off their own controls?

**Yes, with one repair to Tuldok.** The Digits author delivered
working instructions on the first attempt. The first Lab author
had to repair the replay commands by hand. A fresh author using
the fix left every generated command intact. All three recipients
explained the finding before building, challenged it with cases
and reproduced the selected files. Every repeat scheduled zero jobs.

## The wrong study

The Lab project already had an Overview decision. A second study
needed a separate file. Redirecting the Markdown to correction.md
could not tell the generator where its output would go. The summary
selected the earlier question and both replay commands selected
validation-case.md. The original preview stopped because that study
had no saved view. This was a real failure even though the author
recovered before delivery. No unintended job ran.

In ec4d6c1e the author supplies one filename. Summary, preview and
build use it. Python, agent operations and CLI read the same bounded
note. An explicit missing note fails. A stale checksum fails before
checking products. The original decision still opens without a
search for other notes. See the [decision](../../../decisions/project-study-handoff.md#select-one-study-by-filename)
and [example](../../../agent-quickstart.md#pass-the-comparison-to-another-researcher).
The caller still controls redirection. Use one shell variable to
avoid saving to a different filename. Review any additional notes
for local input requirements, since export link review covers the
Overview decision only.

## Repeat the exercise

Use the [author protocol](../plan.md#test-authors-handing-off-their-own-controls),
[repair gate](../plan.md#select-the-study-note-once) and
[private setup](study-handoff.md#independent-readers). Six fresh
GPT-6.2 Sol Low participants received the [author](../control-author.md)
or [recipient](../control-recipient.md) brief, public quickstart and
authorized local operator access. Each had 600 seconds. Use the
original validation source and Git history up to the indicated parent,
an installed CPU interpreter, one numerical thread and 60 seconds per
job. Use 337b4b31 for the first two pairs and ec4d6c1e for the repeat.
The initial authors used 0b38dac4, which added the exercise
instructions to 337b4b31 without changing the executable code. No new training campaign, panel selection or final scoring.

Prepare a new private database and product store for every participant.
After reviewing the author changes use the desktop exporter and verify
the bundle and resulting Git tree. Clone into a new profile with the
input copied to a different location containing a space. Both Lab
readers received the new note's relative path with the snapshot.
The snapshot omits cited history. Exact producer revisions remain
in the receipt and were checked against the author's repository.
Use history when source ancestry must travel. Keep these participant
commits separate from the [canonical deliveries](controls.md#exports-and-compatibility).

| Project | Author parent | Note commit | Recipient HEAD | Bundle bytes | Producer runs in receipt | New receipt targets on recipient |
| --- | --- | --- | --- | ---: | --- | --- |
| Digits | a71863e | 48775df | 48775df | 25,175 | 9ea0ffa, 95c9694 | 22ba5a2, f5a775a |
| Lab | dc7da34c2 | 53d26a2e2 | 3017d3121 | 9,276,496 | 83d4943, cf7d361 | 11b1f5b, 6d42ce1 |
| Lab repeat | dc7da34c2 | 361d8392f | 4a4e5ecae | 9,277,939 | be4d715, a4f2095 | ef98b30, 603bfe1 |

Runs are baseline and validation for Digits, validation and correction
for Lab. Digits also ran its prerequisite data step f062e7b and
4c88bb0 respectively. No scratch runs. All Git trees were clean.
Each author added just the required note. All three exports preserved
the full source tree. No settings, local paths or products traveled.

## Observations

| Participant | Setup s | Built or explained s | Drafted or reproduced s | Finish s | Build command s | Timed commands s | CPU s | Store bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits author | 1.26 | 14.17 | 43.12 | 82.03 | 1.82 | 7.26 | 6.53 | 141,376 |
| Digits recipient | 1.31 | 12.26 | 26.33 | 38.26 | 1.83 | 3.80 | 3.25 | 106,959 |
| Lab author | 1.68 | 17.50 | 39.42 | 80.58 | 4.40 | 11.24 | 10.19 | 60,733,062 |
| Lab recipient | 1.87 | 15.00 | 36.61 | 48.91 | 6.61 | 11.24 | 7.90 | 30,374,484 |
| Lab repeat author | 1.70 | 21.16 | 35.35 | 64.48 | 4.32 | 11.61 | 10.59 | 60,732,398 |
| Lab repeat recipient | 1.93 | 28.56 | 39.24 | 51.97 | 4.30 | 9.36 | 8.38 | 30,373,820 |

Setup includes cloning, profile creation and input relocation with
installed tools. Other marks are elapsed since reading began. The
first build command is included in timed commands and elapsed time.
CPU sums timed user and system seconds. Store sizes are apparent
bytes after observation. Sessions and other tests overlapped.
No coaching or human rescue. No standalone arm, isolated active
effort, token accounting or speed claim. Public documentation
included examples closely matching the controls, including the exact
Lab columns. This tests applying a documented workflow. It leaves
independent design of new scientific criteria untested.

* Digits guessed the output name and truth column, read the definitions
  and source, then retried. The note needed no edits. The first finish
  mark was 65.71 seconds. An extra check used the study block checksum
  in place of the complete decision checksum. Discovery gave the
  correct value. The table includes that recovery. The reader checked
  the archive digest against code and reported no failed commands.
* The Lab author narrowed an excessive search, retried a case-sensitive
  lookup and recovered from an absent python command with python3.
  Local commit 8b7925964 still had the incorrect paths. The author
  amended it, removing the summary instruction and replacing both
  replay paths. The coordinator separately reproduced the original
  preview refusal.
* The repeat Lab author tried --env on plan. They connected the
  interpreter and supplied DATA to build. A privacy search returned
  no matches. The draft changed only in the title and two opening
  paragraphs. Both Lab readers narrowed a truncated snapshot listing.
  They recounted the 1% misses and improvements from the displayed rows.

## Independent checks

Digits used the local UCI handwritten digit images. Both CSVs matched
the standalone bytes. All 360 pairs agreed on majority and centroid,
with 34 and 333 correct respectively. Five neighbors got 349 right.
The reader counted 18 gains and two losses.
Cases 1279 and 1409 both changed a correct 8 to 1. The reader proposed
inspecting the training neighbors and distances. No writer IDs are
available to assess generalization to new writers.

Both Lab pairs matched the validation report and correction CSV.
All 108 values matched the source audit and all 12 published error
pairs agreed. Maximum discrete relative error was 6.868e-14 with no
fallback. Minimum reference norm was 0.02214. Both short axial cases
improved at 64 steps, but the grid 38 short oblique error increased
from 0.0260% to 0.2625%. Both readers rejected the joint prediction.
Five cases improved and both methods missed 1% on the same six cases.
They proposed investigating mixed terms in a separate validation
experiment. These observations concern the same periodic modes.

The original 337b4b31 client replayed each file and returned the
same rows and controls. Use the file-based resume commands on that
version. It lacks named summary discovery. The desktop study-check
on both recipient projects showed the same rows and controls at
desktop and narrow widths with one comparison call per inspection
and no build requests. The two HTTP contract assertions that first
failed were for nested help prose omitted by the publisher. In
42f8972f the descriptions live in operation summaries. The public
inspect client verified the second note and refused a stale selection
and a missing file. The 78-test rerun passed all but the one-sentence
summary check. The shorter help in 53f5a2d2 passed all 21 focused
tests including the registry, HTTP and named study checks. The full
integrated rerun passed all 78 tests in 149.34 seconds. Ten JavaScript
tests passed. All 594 shear, 234 transfer, 3,186 wave,
1,782 equal-duration and 12 text comparisons matched at their existing
tolerances. The [review](review.md) tracks the wider gates.

**Finding the names.** The [first check](../plan.md#carry-the-inspected-comparison-into-handoff)
on the clean Digits delivery used `tu run` to find the output name
cases and `tu table` to read both headers. The direct comparison
with columns case, true, five and centroid and outcome regressed
equaled the saved page, including file hashes, producer IDs and
counts, apart from the two extra agreement checks selected in the
study. No new runs. The [quickstart](../../../agent-quickstart.md)
now shows this route. The coordinator performed this check. Whether
a fresh author will find it remains open.

**Next experiment.** Keep the exact inspected output and column
selection through handoff. The Digits author had to reconstruct
the mapping and the authors repeated targets across commands.
Test whether an author can carry the selection forward without
retyping it, while refusing a changed source or output. Require
the recipient to recover the same rows and controls.
