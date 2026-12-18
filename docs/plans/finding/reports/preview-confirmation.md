# Confirm a reviewed local build

[Protocol 0019bc8b](../plan.md#explain-confirmation-before-an-unattended-build) · [Lab recipients](full-recipients.md) · [Agent instructions](../../../agent-quickstart.md)

**All four first build attempts succeeded.** Neither route reproduced
the closed-input decline seen in Lab. One participant per route per
revision gives no evidence of fewer retries or improved productivity.

## What changed

The plain plan left out confirmation and both comparison previews
printed it after the commands. At ff05c550 the local text previews in
`plan`, `resume` and `check-trials` share one notice beside the opening
counts. It uses the plan already rendered. A blocked plan or one with
zero builds gets no notice. Saving a review still transfers only the
selection. The printed build command leaves approval to the operator.

Four tests failed on the previous display. The five related suites
or selections then passed 94 tests covering plans, requests, builds,
trial comparisons and replay. These included JSON, closed input,
explicit refusal, stale review, shared instructions and command order.
The seven focused tests passed on the integrated revision. Historical
checks matched 5,808 statistics and 25 objective lines.

## Independent attempts

Fresh GPT-6.2 Sol Low readers used Digits 166ca6b, one numerical
thread and separate profiles. Setup below covers profile preparation
before connecting the CPU interpreter. Marked seconds run from start
to finish. Job seconds sum the three run durations. Build seconds
include the CLI when timed separately. All numbers are seconds.

| Revision | Route | Setup | Marked | Jobs | Build | First build | CSVs | Lost cases |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| ce04208a | plan then build | 1.35 | 26.485 | 0.547 | 1.68 | passed | 2/2 | 1279, 1409 |
| ce04208a | resume | 1.37 | 21.523 | 0.597 | 1.85 | passed | 2/2 | 1279, 1409 |
| ff05c550 | plan then build | 1.53 | incomplete | 0.593 | unknown | passed | 2/2 | 1279, 1409 |
| ff05c550 | resume | 1.39 | 20.485 | 0.599 | 1.99 | passed | 2/2 | 1279, 1409 |

- The first reader looked in the wrong steps directory, tried
  `plan --env` without scratch mode and found the fallback archive
  absent. They consulted CLI, plan and build help, reviewed the
  committed plan and passed the verified data path at build time.
- The second reader reported no failures or help.
- The third reader read the project and previewed before marking
  start. They repeated the preview. The interval between marks
  was 13.009 seconds. The first recorded plan call preceded the
  start by 6.415 seconds. They used the project guides, saved
  summary and build help and reported no failures.
- The fourth reader omitted the project folder. After exit 2 they
  used resume help, added the folder and reviewed the plan.

All reported high confidence in the fixed validation comparison.
Observer checks of the run lists and file digests confirmed only
data, baseline and validation succeeded, with no pending jobs on
repeat and clean Git checkouts. Both shared controls agreed across
360 paired rows. Five neighbors got 349 right, centroid 333 and
majority 34. The change gained 18 and lost two. Both losses were
eights that centroid got right and five neighbors called ones.
The cited runs' input histories were unavailable locally. The archive
lacks writer identifiers. These checks establish neither independence
by writer nor a new final result.
