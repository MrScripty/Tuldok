# Identify who checks the local data

**Both readers identified the source of the expected data identity
before rebuilding.** The [previous Lab reader](build-selection.md#next-experiment)
attributed the digest to the receipt. This exercise explicitly asked
for the distinction. It tests whether a reader can find the answer.

## What changed

Generated instructions cite the definition and field that supply an
expected digest. Only a definition can authorize Tuldok to check the
input. The receipt identifies outputs, producers and input fingerprints.
A name added by the author can describe data checked by project code.
The [review decision](../../../decisions/project-study-handoff.md#keep-validation-instructions-within-their-reviewed-scope)
keeps this distinction across preview, handoff and execution.

In the [desktop](../../../researcher-quickstart.md#check-a-validation-study)
expand **Expected local inputs** on the checked comparison. No new
request or data scan is needed. Both old and new recipient checkouts
passed keyboard, content, unchanged run history and 480-pixel width
checks. The initial summary still reads only the note and manifest.

![Lab shows the declaring step and expected directory digest](screens/lab-input-source.png)

![Digits directs the reader to the code that checks the data](screens/digits-input-source.png)

## Repeat the transfer

Follow the [protocol](../plan.md#show-which-definition-pins-each-local-input)
and [selection exercise](build-selection.md#repeat-the-exercise) at f6b0dd1b.
Start from Digits a71863e and Lab dc7da34c2. Give fresh GPT-6.2 Sol Low
authors the [brief](../control-author.md) and both transfer tasks.
Ask them to identify the input source without copying the digest.
Give fresh Sol Low [readers](../control-recipient.md) the Git deliveries
and relocated inputs. Ask them to distinguish definition, script and
receipt in their pre-build assessment. Supply the Lab note path with
its snapshot. Keep the same 600-second budget per participant, one
numerical thread and 60 seconds per job.

| Project | Note commit | Recipient HEAD | Bundle bytes | Author runs | Recipient runs |
| --- | --- | --- | ---: | --- | --- |
| Digits | 29ab3ef | 29ab3ef | 25,315 | f1584ff, e4ee13b, 85ffd36 | ceb706f, f4fadea, d3ee75c |
| Lab | 0adc8ec45 | 4116e37f5 | 9,275,801 | 30455a0, c498921 | f83f528, a6c8618 |

Runs are Digits data, baseline and validation or Lab validation
and correction. No other jobs ran. Both Git bundles verified and
the trees matched. Each author committed only the note. Digits
included history. The Lab snapshot omitted cited revisions. I checked
the original runs and revisions against the author's checkout.
These exercise alternatives leave the candidate projects unchanged.

| Participant | Setup s | Built or explained s | Drafted or reproduced s | Finish s | Build command s | Timed commands s | CPU s | Product bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits author | 1.60 | 18.41 | 36.51 | 50.76 | 1.76 | 6.41 | 5.58 | 141,826 |
| Digits recipient | 1.28 | 22.52 | 36.37 | 36.78 | 1.96 | 3.36 | 2.74 | 107,410 |
| Lab author | 1.67 | 14.19 | 38.88 | 65.58 | 4.42 | 12.66 | 11.39 | 60,732,085 |
| Lab recipient | 1.82 | 29.55 | 39.05 | 51.55 | 6.52 | 11.32 | 8.12 | 30,373,571 |

Use the [same timing conventions](build-selection.md#deliveries-and-observations).
Setup includes clone, profile, database and input relocation with
installed tools. Milestones are elapsed from the brief. First build
time is included in timed commands. CPU is timed user plus system.
Product sizes include recipient desktop checks. Sessions and tests
overlapped. There was no standalone comparison, token meter, isolated
active time or human preference assessment.

* Digits supplied DATA by name and added a prose reference to the
  script. The reader found the constant in digits.py and the check
  in local_archive.py, then independently hashed the relocated file.
  The data definition specifies a command and declares no data digest.
  The author initially listed a missing notes directory and created
  it. They repeated run IDs after checking the headers.
* Lab generated the note without editing. The reader found the tree
  identity in steps/bank-validation.json, identified the script that
  consumes the bank and distinguished both from the output hashes.
  Both participants narrowed truncated listings. The author retried
  a controls heading search. No Tuldok command failed or required help.
* Both authors transferred the selected work and table mappings using
  private reviews. Neither copied the data digest. Both repeated local
  arguments and paths during verification. I checked the build targets
  and recomputed the table selections against the delivered receipts.
  Client 5318f577 returned identical study checksums, rows, controls
  and expected inputs on all four checkouts. The new client matched
  both prior deliveries without new jobs.

## Integrity and regression results

Digits reproduced both standalone CSVs byte for byte. All 360 pairs
agreed on the controls, with 34 majority and 333 centroid successes.
Five neighbors got 349 correct, fixing 18 and losing two. The reader
identified the two true 8s classified as 1 and the missing writer IDs.

Lab matched the report, 108 audited values and 12 published pairs.
The discrete maximum was 6.868e-14 with zero fallbacks. The smallest
reference norm was 0.02214. Both short axial errors improved but the
grid 38 short oblique error rose from 0.0260% to 0.2625%. The reader
rejected the joint prediction. Neither project scored a reserved panel.

A fixture with mixed scopes exposed a separate bug. The validation
command requested HOLDOUT from the final step. The original code
failed that test and two definition attribution assertions. After
the fix five focused cases passed. The broader 93 Python tests
include those cases. An extended final-only runtime check also
passed. Tests cover a changed pin, shared inputs, conflicting use
of one variable, missing local files and CLI and Python agreement.
Ten JavaScript tests passed. Reassessment matched 594 shear, 234
transfer, 3,186 wave, 1,782 equal-duration and 12 text comparisons
at the original tolerances with unchanged reports.
