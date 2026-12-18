# Can an operator challenge a result from the workspace?

[Protocol 5fb25be4](../plan.md#observe-a-recipient-checking-the-frozen-comparison) · [Automated reproduction](overview-replay.md) · [Earlier reading exercise](overview-readers.md)

## Repeat the observation

Use Tuldok 165d0e56 with the [retained Lab profile](coverage.md).
Open the project from the desktop in a fresh 1366 × 768 Chromium
session for each participant. Sign in as local owner and wait until
Overview has the research questions and the committed report. Supply
the registered prompt verbatim. Keep the original data read-only.

In this exercise a local driver allowed the operators to read the
rendered page text, take screenshots, scroll, press ordinary navigation
keys and click an exact visible label. On a file picker they could
select either HANDOFF.md or equal-duration-replay.json. They could
filter page text, including content below the fold. The browser
blocked writes to project operations. The driver supplied no
suggested clicks. Stop after four minutes even if incomplete.

Record actions, delays and responses to project.resume separately.
Cross-check individual cases, scope, file matches, objective totals
and control status against the operator's profile with

```bash
tu resume projects/surrogate-lab equal-duration-replay.json --include-final --json
```

Validation covers one report. The frozen benchmark adds six files.
The 1% objectives refer to relative errors across 32 cases for each
fit. The case list can show up to ten misses per objective. Reopening
the list is a display operation. A check cannot demonstrate a new
scientific result or establish that an agent independently rebuilt
the outputs.

## First session

The operator opened the report, tried Compare, then Benchmarks.
Two exact-label attempts on the benchmark dropdown timed out at
2.2 seconds each. The driver has no native select action. They
inspected the Map, returned through Overview and the validation
report, then used Analysis and checked Needs you. The 31 inputs
after the observer's startup probe included a screenshot. The
operator reported brief loading, no help and high confidence in
the correction. No receipt was selected and no resume request
occurred. This fails the required check.

They corrected both panels using the written counts and checked an
actual row in Analysis. On n26-m2-a13-64-axial the time fit missed
1% at 6.36%. The original step missed at 6.28%. On the corresponding
64-step oblique case the error was 0.863%. The CLI per-case values
were 0.06360652, 0.06275086 and 0.00862782. They proposed a fresh
short-wave comparison with a higher-order spatial correction.

They correctly left reproduction unresolved. They also raised a
possible discrepancy between results and files. The workspace
combined two independent states in one warning. At this revision
`tu status` lists six unsaved benchmark summaries, including
equal-duration, and zero changes to result files on disk. This
status does not tell a reader whether any receipt files matched.

## Second session

The operator opened the full report, tried Compare and then Benchmarks.
They tried the dropdown, table and keyboard, inspected the list of
time-fit misses and selected the 64-step axial case. Of 98 driver
inputs, six exact-label actions hit the 2.2 second timeout, four on
the benchmark choice, one subject and one tolerances label. They
reported brief loading, no help and high confidence in the local
case and benchmark totals. No receipt selection or resume occurred.
This also fails the required check.

They reported agreement on all 1,782 published statistics at
2ef6603ae499. The CLI confirms zero mismatches within the original
tolerances. They recognized that this left file identity and fresh
reproduction open. They correctly gave the 6.36% error against a 1%
limit on n26-m2-a13-64-axial, both fit totals, 32 passing discrete
controls and a proposal to test a spatial correction on fresh waves.

## What to change

Both operators rejected the draft and identified a real miss but
neither checked the receipt. Both opened the full report at once.
The chooser moved below the entire report. The first view labelled
it Choose receipt without saying what it could verify. Both operators
also mentioned the file warning. Test keeping the scope and purpose
of the check next to the opening claim, even with a long report open.

The 31 and 98 inputs span 116 and 145 seconds respectively from first
to last action, excluding the written answers. Page text included
all scrollable items and could exceed 100,000 characters. Exact-text
clicks are a poor substitute for a native dropdown. These results
describe a small assisted interface to an actual browser. They cannot
establish what a human researcher would notice or prefer. No command
was approved and the frozen results remain unchanged.
