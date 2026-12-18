# Keeping the check beside the claim

[Protocol 46f59eac](../plan.md#keep-receipt-checks-visible-with-the-claim) · [First two operators and method](live-overview.md) · [Receipt comparison](overview-replay.md)

The opening control used to say Choose receipt. Expanding the report
put that control below all 158 lines of the Lab handoff. Both original
operators expanded it. At baf4405d **Check local files** describes
the task and stays above the expanded text. A separate receipt still
requires deliberate selection, followed by an explicit scope. Moving
the prose leaves the file, in-flight request and result in place.

The other change is a more specific warning. At 88661250 the desktop
adapter uses the two lists the store already returns. The first
adapter check failed on the old combined text. All 18 workspace read
tests passed after the change, including both lists empty, each alone,
both together, truncation and zero requests while rendering. At
8466f345 the [owner check](../summary_warning_check.py) found the
same six pending summaries as the CLI. No disk changes appeared.
All seven receipt files matched and the status remained unchanged.

The [four-copy browser exercise](../overview_replay_check.py) initially
failed on the absent Check local files action. The updated exercise
opens the chooser with Enter while the report is expanded and
collapses it before checking. It also reopens the report after a
partial check and verifies no new requests. All four profiles passed.

## Independent repeat

Use the same retained Lab comparison, prompt, exact-label driver
and four-minute cap as the [first pair](live-overview.md). Each new
participant received a fresh signed-in browser. Their start times
below use their own first interaction. Request times measure from the
browser sending resume to response headers. They exclude setup and
reading time.

### First repeat operator

Passed. The operator opened the full report, chose **Check local
files**, selected equal-duration-replay.json and requested validation
and final together at 13 seconds. The single request took about
0.69 seconds. They opened the time-fit misses and the seven-file
detail. Twelve driver actions spanned 21 seconds.

They distinguished the four byte matches from three comparisons
of normalized observations, where commit and production metadata
are excluded. All seven had different local producer IDs from the
cited runs. The CLI agreed. They reported 20 of 32 time-fit cases
and 3 of 32 spatial cases within 1%, all 32 controls passing and a
6.36% time error on n26-m2-a13-64-axial against 1%. They correctly
left independent execution unresolved. They proposed a higher-order
spatial correction on fresh paired waves with the original controls.
Initial page text was truncated. Filtering it and briefly waiting for
the response sufficed. They reported high confidence and no help.

### Second repeat operator

Passed. After opening the report this operator chose the same JSON
file and selected both panels at 13 seconds. The single request took
about 0.67 seconds. They opened the time-fit misses, selected the
64-step axial example and inspected the seven producers. They too
distinguished four byte comparisons from three normalized results,
reported both fit totals and recognized that independent execution
remained unverified. They identified the same 6.36% miss against 1%,
noticed the increase from the original 32 steps despite narrowing
of the directional gap, and proposed a higher-order spatial correction
on fresh waves while reserving a new confirmation panel.

Clicking the text of a miss gave no further detail. They continued
to Compare, which had no selection, and Benchmarks. Two exact-label
attempts on the native dropdown timed out at 2.2 seconds each.
Sixteen inputs spanned 50 seconds. They reported a brief wait for
the file check, high confidence and no help.

## Interpretation

Both repeat operators compared the frozen files and inspected the
evidence. Neither original operator did the file comparison. All four
readers corrected the scientific draft and identified an actual miss.
The operators used the same model family, a short list of two files
and the same project. The report and status presentation changed
together. Two successes cannot identify the cause or establish a
preference or productivity advantage. There was no new model run.

The remaining wrong turn suggests a direct route from a missed case
to the corresponding recorded observations. Preserve the exact
checked producer and case when moving into detail. Reopening whatever
is newest could silently substitute a different run.
