# Check a prediction from a plain receipt

[Protocol dfa6052a](../plan.md#inspect-validation-predictions-from-a-plain-receipt) · [Signed-in exercise](../receipt_predictions_check.py) · [Decision](../../../decisions/project-replay-coverage.md#choose-prediction-files-from-the-checked-comparison) · [Original comparison](digits-receipt-repeat.md)

At a19a7c48 the receipt showed the two local validation producers,
but there was no action to inspect either CSV. The CLI could already
compare them. At 7e5f83bc use the third recipient checkout at
40e0a8f. It includes a later voting experiment. The original study.json
has no saved view. From its Git root run

```sh
tu resume project study.json --table neighbors cases --compare baseline cases case truth neighbors centroid --outcome regressed --json
```

In **Train → Choose file** choose study.json and **Check validation**.
Expand the file evidence. Select **Inspect CSV · steps/neighbors ·
cases**, then **Compare classification predictions**. Select the
baseline output from steps/baseline. Use case, truth, neighbors and
centroid in that order. Choose **Compare predictions**, then
**Regressed**.

![The two losses and the checked validation runs](screens/receipt-predictions.png)

The selected producer was fe47c80bd2804f4f87c12739256ed761.
The control was c7d82ec0db494d3eb38b6eaab0c50320. The signed-in
response equaled the CLI table. Across 360 pairs there were 18
improvements and two losses. Both losses, 1279 and 1409, were
eights correctly classified by the centroid and called ones by
five neighbors. This reuses the original validation data. It says
nothing further about other writers or the later voting experiment.

## What was checked

The first comparison required one resume request, no product list
and four table requests. These covered the selected preview,
baseline columns, paired predictions and regression filter. **Back
to receipt** restored the open evidence without another request
for that comparison. The table also fit a 480 pixel viewport.
A separate authorized full check included frozen results. The
validation choices stayed the same. Opening the same CSV directly
from the run exposed other exploratory choices.

Changing the cited file hash first triggered an invalid trial
binding. My test expected a difference and failed on the missing
state. The corrected exercise keeps that refusal. For a separate
receipt without trial citations, changing the expected hash
gave a file difference. Neither response offered CSV inspection.
No stored files were edited for these checks.

The [study exercise](../train_receipt_check.py) verified return
to saved Digits rows from Train and Overview. Overview used a
simulated discovery result and real verification. The empty study
still required rebuild review. The Lab benchmark exercise still
passed. The [linked follow-up](../link_check.py) opened the same
aggregate counts as the CLI and no longer listed products when
the reader asked for comparison controls. All five browser
exercises passed again after integration. The four Digits runs
were unchanged. Twelve output table and paired history tests and
18 workspace read tests passed. This scripted exercise leaves
independent discovery and preference open.

## Independent validation readers

[Protocol cd2db0a2](../plan.md#independent-review-of-validation-predictions) · [Task](../prediction-brief.md)

Two fresh GPT-6.2 Sol Low readers started in Train in separate
signed-in browser sessions on the same private checkout. The driver
offered study.json, visible page text, native options, selection by
label, clicks, scrolling, screenshots and keyboard controls. It
blocked writes, final checks and table reads outside the two
validation producers. No hints on the controls or columns. A
four-minute limit applied. The span covers first to last driver
input, excluding launch and writing the answer.

O first opened the baseline and then switched to neighbors as the
selected output. The browser requested the baseline again just to
populate the column choices. O used the correct direction, verified
both lost cases and returned to the checked report. O proposed
comparing uniform and inverse-distance votes on fresh stratified
folds, keeping track of errors that turned an eight into a one.
The recipient had already tried weighting on the old split.

P explored Compare, Analysis, System and Overview. An exact-text
click timed out after 2.2 seconds. P reopened the receipt on
Overview and chose the candidate file directly. The second receipt
check occurred before the comparison. Returning from the CSV
inspector did not trigger it. P also suggested fresh splits for a
comparison against weighted voting.

| Reader | Inputs | Span | Receipt checks | Table requests |
| --- | ---: | ---: | ---: | ---: |
| O | 18 | 33.38 s | 1 | 5 |
| P | 28 | 68.14 s | 2 | 4 |

Both found the original local producer IDs and reported 18 gains
and two regressions across 360 pairs. Both identified the cases,
truth and both predictions correctly, limited the finding to one
split and returned to the checked receipt. Neither requested a
product listing or a final check. Both reported high confidence
without assistance. O reported no wait and P a brief wait. All
four run records remained identical. These sessions establish
independent use on this delivery only. They also show the cost of
making readers discover the comparison direction and manually map
both files. No human preference or productivity claim.

## Reusing the control columns at e466f7f8

[Protocol ea2706fa](../plan.md#reuse-known-columns-when-choosing-a-validation-control) · [Decision](../../../decisions/project-replay-coverage.md#reuse-column-names-within-a-comparison)

After correcting a test helper that left the narrow-screen assertion
without its row locator, the original desktop reproduced O's five
table requests. The third retrieved the first page of the baseline
again for the form. Repeating O's order now needs four requests.
Opening neighbors first also needs four. Each order uses one receipt
check, no product list and two paired reads naming both producers.
Both filtered responses matched the CLI table above.

A separate full check requested fresh columns once even after
switching to the same output and back. A simulated preview with a
different file hash at the same run and output required another
read. A saved study supplied its own control columns. The damaged
citation and mismatching receipt still offered no inspection.

The five signed-in exercises passed again after local integration,
including the linked follow-up, matched and pending studies and Lab
return. All four Digits run records were unchanged. The 12 output
table and paired history tests and 18 workspace read tests passed.
These measurements count requests. They do not measure whole-task
effort or resolve the difficulty of finding the comparison.

## Choose the changed model and the baseline

[Protocol 629440fe](../plan.md#choose-the-direction-of-a-prediction-comparison-on-the-report) · [Decision](../../../decisions/project-replay-coverage.md#select-both-prediction-roles-on-the-checked-report)

![Choosing validation files before mapping prediction columns](screens/receipt-direction.png)

At ea141ac3 open the same study.json in Train and check validation.
Under **Compare validation predictions** choose neighbors as changed
and baseline as control. Choose columns and continue with the original
mapping above. The previous desktop failed the test for this action.
At desktop and 480 pixel widths both roles fit. Both started empty,
and neither exposed a frozen file or the later experiment. Selecting
roles requested no rows. The paired result matched the CLI. Swapping
the roles and columns gave two gains and 18 regressions.

Five signed-in exercises passed before and after integration. The saved
study retained the roles after a return and supplied the control
columns from the checked table. The aggregate, missing study, changed
evidence, single-file inspection and Lab return remained usable.
All 18 workspace read tests passed.

Two fresh GPT-6.2 Sol Low readers, Q and R, used the [same brief](../prediction-brief.md)
and guarded browser as O and P. Both went directly from the expanded
evidence to the new controls, chose the intended direction on their
first attempt and returned to the checked receipt. Each checked
validation once. Neither asked for a product list, final evidence or
outside help. Both reported high confidence, no wrong turns or waits
and the correct producer IDs, counts, lost cases and predictions.
Each proposed a distance-weighted comparison on the same validation
split. Matching outputs alone cannot show an independent fit, and
the receipt does not say what later experiments already tried.
All four local runs stayed unchanged. This demonstrates discovery
on this delivery only. Human preference is still unknown.
