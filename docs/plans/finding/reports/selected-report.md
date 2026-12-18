# Read the explanation alongside the file checks

[Two comparisons](../plan.md#independent-review-of-a-study-with-two-receipts) · [Browser method](live-overview.md) · [Selected report](../plan.md#read-the-selected-report-before-checking-it) · [Decision](../../../decisions/project-replay-coverage.md#inspect-the-report-on-overview)

## Two initial readers

Both fresh GPT-6.2 Sol Low readers on 846033f3 used the
[combined Lab study](delivered-experiments.md) at db5ff74eb.
Each independently selected both receipts, requested validation and
final for each, distinguished a local match from an independent
execution and corrected both claims. Both traced the first quarter-step
time miss through the example and file list. Neither needed a new
case query. Both reported brief waits and high confidence without
help. Both saw a broken pipe from filtering the long page through head.

| Session | Inputs | First to last input | Original request | Quarter request |
| --- | ---: | ---: | ---: | ---: |
| A | 13 | 38.11 s | 0.68 s | 0.65 s |
| B | 13 | 37.03 s | 0.69 s | 0.66 s |

These intervals exclude startup and writing the answer. Requests
measure time to response headers. I closed A's browser after their
first submitted answer while they were still reviewing. They reported
a refused later read. Retain the submitted findings and treat A's
navigation interval as truncated. B finished without interruption.

A proposed another run on the same frozen panel. This could support
an exploratory comparison only. B proposed fresh grids and a common
continuum reference. Both met the evidence and interpretation criteria.
Only B gave a proposal suitable for a new confirmation.

## Independent checks

For the [original and linked files](linked-receipts.md), run the CLI
from the Git root with the original profile. Use the full scope on
HANDOFF.md and request observation rows on the extension.

```sh
tu resume projects/surrogate-lab HANDOFF.md --include-final --json
tu resume projects/surrogate-lab docs/quarter-step-validation.md --observations --json
```

The original matched all nine citations and 360 rows including final.
The extension matched six citations and 72 rows with final undeclared.
Counting velocity_rel_l2 above 0.01 gave one time and two spatial
misses among four validation cases in each implementation. Both
operators identified n24-m2-a10-axial-quarter and time run
edf73e7e0f7644eea6d3c94343e2e679. Their displayed 0.0494 agrees
with 0.049413012542974234. Both discrete controls had maximum
relative error 3.5920111145605824e−14, rounding to 3.59e−14.
Only the written note explains the draft's earlier 3.60e−14.

## Local preview

[1366 pixels](screens/report-1366.png) · [480 pixels](screens/report-480.png)

The picker previously sent a selected file for comparison without
offering to show its explanation. **Read selected file** now opens
the author's note locally. The file check still needs a separate
request. Selecting the same path again reads an updated copy.

In the [browser check](../selected_report_check.py) the preview was
absent on 846033f3. The first delayed-read test used an evaluation
method the browser's content policy refused. Waiting for the visible
reading message allowed the test to proceed without changing policy.
At d7c32c53 the earlier linked-receipt exercise caught a missing
named region after rejecting an oversized file. At 734a4d13 the
size warning uses the same named result as other local failures.

One selection caused zero reads until opening or comparing. Preview,
collapse, reopen and two explicit checks read the file once and made
two resume calls. Checking first on a second selection and then reading
used one read and one call. Both orders sent the exact selected note.
Replacing a slow selection with JSON left only the new text visible.
Both Overview and Train rejected invalid UTF-8 and oversized input
locally. The local preview opened no links or images.

These checks used the existing private Linux desktop harness with
Xvfb, installed Playwright Chromium headless shell, GPU disabled
and Playwright's default sandbox settings. The host had 32 GiB
shared memory. The scripted sessions ran under a 130 second ceiling.
The read-only live driver stopped on closure or after 330 seconds
inside a 380 second wrapper. The participant cap was four minutes.
This is browser coverage on one host. Human preference remains open.

## Check the correction

[Independent challenge](../plan.md#challenge-the-interpretation-of-the-two-implementations)

Two further operators used 734a4d13 with the same brief as each
other. Both started with a new browser and no prior discussion.
The task now required checking the corrected control error and the
sampling argument, so the navigation intervals are not comparable
with those of A and B.

C passed. They opened a quarter-step benchmark, checked the time
miss and its producer and returned to Overview. Opening the handoff
with Needs you expanded timed out, as did requesting a third instance
of Check validation. They closed the panel, found the file through
the handoff, opened **Read selected file**, then chose the second
validation action. The two driver timeouts were 2.2 seconds each.
The six files matched validation only. They reported the corrected
number as the authors' statement, two reused pairs, the shared code,
a fresh panel and a common continuum reference. They traced the first
time run and its exact value, 0.049413012542974234 against 0.01.
They reported brief waits, no help and high confidence in the file
and case checks. Their 26 inputs spanned 71.68 seconds with one case
request and one receipt request. The latter took 0.68 seconds.

D passed. They followed the report to the local picker, read the
selected file and compared its validation outputs. They opened both
time misses and all six file records. Both measurements displayed
0.0494 against 0.01 for the same case, with distinct producers
edf73e7e0f7644eea6d3c94343e2e679 and a9b3d4b4e6044f4cb8bf5196648f73e8.
They described the correction, the shared two pairs and the proposed
fresh panel with a continuum reference. They attributed the maximum
to the prose and left final evidence unconfirmed. They reported a brief
wait and high confidence in the displayed results without assistance.
Their 12 inputs spanned 36.29 seconds. The one comparison took 0.46
seconds to response headers.

All 19 local run records were identical before and after both rounds.
Neither C nor D could verify the precise maximum from the displayed
count of zero misses. That needs the measured value of the largest
control error, even though every control passed. A second limitation
is that the picker only offered two files and the driver let operators
read text below the fold. This cannot establish unassisted discovery
in a large checkout. The four prior browser cases and 18 workspace
read tests passed. All 25 historical objective outcomes and 5,808
statistics were unchanged.
