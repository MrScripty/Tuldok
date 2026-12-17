# Check the controls without a separate CSV audit

**Both readers did it.** The [input review](local-requirements.md)
and [saved view exercise](evidence-view.md) required a separate file audit on
both tasks. This time two fresh GPT-6.2 Sol Low readers each checked
the assigned controls through the saved view. Both also identified a
failed control outside the displayed rows of a separate synthetic
comparison whose files matched the receipt. The new brief explicitly
prohibited direct product access. This establishes feasibility on
these cases. It does not measure preference or effort saved.

## What ran

Use Tuldok c47e2987, the [protocol](../plan.md#review-controls-with-the-comparison),
[reader brief](../control-reader.md) and [profile setup](study-handoff.md#independent-readers).
Prepare separate private profiles and local checkouts from the
exports below. Follow each project's registered instructions to
reproduce validation with one numerical thread and 60 seconds per
job on the installed CPU interpreters. Also reproduce the separate
Lab correction, reusing the original validation. No recorder, final
evaluation, tuning or new scientific data. Inside each disposable
environment use the [practice script](../control-practice.sh) to
create a separate new Git project and run its two synthetic steps.
Run it once as coordinator, before giving the profile to a reader.

```bash
bash "$APP/docs/plans/finding/control-practice.sh" "$D/practice" paired
```

Use numeric instead of paired for Lab. Each reader gets the brief,
checkout, public quickstart and practice path with all products
present. Allow 600 seconds. Do not disclose the injected failure.
Retain timed commands and wrong turns. Check both Git trees and
run lists again afterwards. No new jobs during either reading.

| Reader | Profile s | All preparation s | Original s | Finish s | Timed s | CPU s | Product home bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits | 1.43 | 7.03 | 9.78 | 22.17 | 1.47 | 1.40 | 118,781 |
| Lab | 2.07 | 14.49 | 20.23 | 45.13 | 2.99 | 2.86 | 30,389,170 |

Profile includes clone, database, input copy and configuration with
installed tools. All preparation includes profile, original rebuilds
and practice setup. Reading starts afterwards. Original and finish
are elapsed marks from that start. Timed commands are included in
elapsed time. CPU sums their user and system seconds. Storage is
apparent size including the synthetic project. Sessions overlapped.
No coaching, active effort attribution, token totals or standalone
arm. One reader per project. The previous exercises included a
rebuild during the session. Do not compare the clocks as a speedup.

## Decisions

* Digits data 71482b73, baseline 0c5e55d9 and validation cf196dd6.
  The reader found 34 and 333 correct for majority and centroid
  respectively, identical across all 360 pairs. Five neighbors got
  349 right, gaining 18 and losing two. Both losses were 8 to 1
  on cases 1279 and 1409. This split cannot establish accuracy on
  new writers. The reader proposed a writer-disjoint test. Their
  first tuldok help command failed. The documented tu worked.
* Lab baseline fc5f1d32, validation ab048a8c and correction f012a9ef.
  The reader correctly attributed both narrower gaps and both
  misses of 0.001 to the original study. For the correction the
  maximum discrete relative error was 6.867971073339685e-14 and
  minimum reference norm 0.022142784678367517. All 12 passed with
  no fallback. Reject the prediction because grid 38 short oblique
  error rose from 0.0260% to 0.2625%. They recommended testing
  mixed terms with fresh modes. They tried the view on the original
  file-only report, recovered from the CLI guidance and used the
  separate correction note. A shell quoting error preceded a
  successful document read. It failed before the timed command.
* Practice only. Digits runs 7d682d41 and a3f87166 had exactly
  one disagreement in 23 pairs on sample-21. The visible loss
  sample-02 was unrelated. Lab runs 90b13e82 and 7bcf174d had
  two relative misses. One passed via the same-case absolute
  fallback at equality on sample-08. Only sample-22 failed both
  limits. Both readers gave the correct case, denominator and
  decision. Both expressed high confidence in the specific checks.

The observer independently checked both original pairs against the
standalone files, every Digits case and control, 108 archived Lab
values and all 12 published pairs. The correction consumed the
actual validation run. All four repositories stayed clean.
The matching Lab correction is still a rejected prediction.

## Exports and compatibility

The [decision](../../../decisions/project-study-handoff.md#compute-controls-from-the-same-captured-rows),
[contract](../../../contracts/script-v1.md#controls-in-a-saved-view) and
[walkthrough](walkthrough.md#check-controls-behind-the-visible-rows)
describe the shared reader. Only selections and limits travel in
the new optional block. The CLI and Python generated identical drafts.
The earlier receipt, inputs, author decision and view stayed intact.

* digits-controls14.bundle includes history at 166ca6b, 32,017
  bytes. The archive is still an author requirement.
* lab-controls14.bundle is snapshot be3f13a1c of ca66d9375,
  9,197,317 bytes. Preserve the original history for cited work.
  The exporter also reported 81 project warnings, the training bank
  and 66 summaries with missing source revisions.

Both exports verified with Git and cloned with identical trees.
Git ignored the local-clone option for bundles. Earlier Tuldok
f1aed034 and c47e2987 returned the same files, approval scope,
steps and displayed rows for all five notes. Earlier readers
lack control summaries. All repeat plans scheduled zero jobs.

## What changed after the exercise

The numeric reader wanted to see the absolute value for the failed
case. At b8073b07 the first exception also shows the selected and
baseline values or the primary and fallback values. The original
summary now calls out file-only checks. The synthetic mismatch
shows B against A. The numeric miss shows 2e-10 and 2e-12 against
1e-10 and 1e-12. These local examples never enter the study note.

The reader used the CLI to visit the second page. The desktop saved
view stopped at page one. At 3426bf05 both desktop routes use the same
paging controls as ordinary CSV inspection. The checked project
note accepts an offset like a separately opened study. The reader
exercise preceded both changes. No fresh participant or human
assessment of those improvements yet.

## Verification and limits

* Two regression tests failed on the previous handoff schema.
  The wider 71-test run also exposed an obsolete private helper
  import. The command and numeric preservation test now targets the
  shared step copier in 5c0f3439. All 71 passed together. Three
  further tests failed before the first exception values and summary
  change. Eighteen focused tests then passed.
* The first page test exposed a missing Python offset. The first GUI
  probe referenced an absent local variable. After correcting that
  probe it failed at the missing Next rows button. Chromium now
  covers both projects and practice comparisons. At 480 pixels
  both opening routes showed rows 21–23 with keyboard focus on
  the range, the same control totals and exactly one inspection per
  explicit page change. Returning from raw inspection caused no
  comparison call. A recheck kept page two. A changed checksum was
  refused. A missing product removed the matched page. The combined
  Python run passed 75 tests, including registry and HTTP contracts.
  Counts across these suites overlap.
* Run [the desktop harness](../../../../tests/research_workspace_gui.py)
  with study-check on each prepared manifest and table-check on
  Digits. Use a new output folder for each run. Direct inspection
  covers keyboard paging on 360 rows, a delayed response arriving
  after a newer filter, both themes and source return. All ten
  JavaScript checks passed. Stored assessments preserved every
  original miss. All 594 shear, 234 transfer, 3,186 wave, 1,782
  equal-duration and 12 text comparisons matched at prior tolerances.

An author can omit or misstate a rule. Review the selection against
the protocol. This check covers named CSV cells only. On an explicit
page request the service verifies the current products again. It
does not retain data across inspections. See the [review](review.md)
for the broader gates.
