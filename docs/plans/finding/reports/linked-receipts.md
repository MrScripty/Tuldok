# Check the original comparison and an extension together

[Protocol e311a74d](../plan.md#inspect-both-original-and-linked-evidence-on-overview) · [Merged study](delivered-experiments.md) · [Check ownership](../../../decisions/project-replay-coverage.md#inspect-the-report-on-overview)

The original study matched 360 observations including its frozen
final comparison. The quarter-step extension matched 72 validation
observations. **The extension has no declared final result.** Its
time fit missed the 1% limit on one of four validation cases in each
implementation. No new scientific work ran.

[Overview at 1366 pixels](screens/linked-1366.png) · [At 480 pixels](screens/linked-480.png)

## Repeat the signed-in check

Use Lab db5ff74eb with the 19 retained runs. Capture the JSON from
`tu runs projects/surrogate-lab --json` before and after. Open the
project as owner and run [the browser exercise](../linked_receipts_check.py)
with the Playwright page, project folder and screenshot directory.
Put the same profile's tu launcher on PATH.

At 7f06a9cc the embedded receipt suppressed the picker. After
restoring the picker the next check failed because the Markdown
renderer exposed the path only on hover. At fdd004c4 **Read full
handoff** shows the path beside the author's link text. Choose
**Check another receipt** and select docs/quarter-step-validation.md
from the trusted checkout. The workspace never follows the link.

Opening, expanding, selecting and collapsing caused zero resume calls.
The two explicit comparisons made two calls including a duplicate
click while busy. Both agreed with CLI on coverage, files, assessments,
receipt checks and plan counts. Both planned zero builds. The first
result survived a second comparison and two local refusals for invalid
UTF-8 and a file one byte over 256 KiB. The full listing of 19 runs
stayed byte-identical. Both widths fit the handoff card. The narrow
application navigation still scrolls horizontally.

## Regression checks

One replay test process exited with status 143 and one browser launch
timed out while sharing a test profile. The cause was not established.
Separate private profiles passed all 34 replay tests and the [four
prior browser cases](overview-replay.md). The integrated version
passed all five browser scenarios. All 18 workspace read tests passed.
All 25 historical objective outcomes and 5,808 statistics stayed
unchanged. These are scripted observations. Independent discovery of
both checks and human preference remain open.
