# Nine matching files with no published summary

[Protocol 8c350b26](../plan.md#distinguish-file-agreement-from-git-summary-agreement) · [First delivery](full-recipients.md) · [Decision](../../../decisions/project-replay-coverage.md#report-independent-outcomes-separately)

The first recipient completed a full rebuild and correctly interpreted
the result. Their transcript showed all declared files matched followed
by three lines saying reproduction unavailable. All nine result
files matched under the normalization rules. The author had committed
no benchmark summary for the separate statistical comparison.

The CLI now identifies the Git summary comparison explicitly in
receipt and paired history output. The desktop shows the same
assessment even when the benchmark has only tolerances. A local
summary can be unsaved with or without a previously committed file.
The assessment reason explains why comparison is unavailable.

[Overview on a narrow screen](screens/summary-scope.png)

## Repeat the check

Use the fully rebuilt c6c5569f5 handoff, or its independently
extended checkout c252c93ee with the same products. On a fresh
signed-in Overview run the [desktop check](../summary_scope_check.py)
with the candidate CLI on PATH. The exercise checks all three
unavailable assessments and nine matches against the CLI JSON,
then opens the final benchmark using the keyboard. It checks the
local summary warning and compares run lists before and after.

The CLI assertion first failed against the original output. An early
rerun started the subprocess in the archived version's directory and
repeated the failure. After correcting that working directory, the
desktop assertion failed because Overview omitted all three summaries.
Both passed after the change at 1366 and 480 pixels. The full receipt
used one request, with zero assessment requests until opening the
benchmark. No work ran or was saved.

The original [seven-file comparison](checked-case.md) still displayed
the measured cases, file matches and exact prediction. Both profiles
are stored examples. This check establishes presentation and agreement
across the interfaces. Independent discovery of the updated wording
remains untested.
