# Check a receipt on Overview

[Protocol 2f9a43fe](../plan.md#check-a-receipt-directly-from-overview) · [Reader observations](overview-readers.md) · [Decision](../../../decisions/project-replay-coverage.md#inspect-the-report-on-overview)

In the [retained Lab comparison](coverage.md), all seven files matched.
The time fit missed the 1% threshold on 12 of 32 cases and the spatial
fit on 29. Both results are visible together. Each list of examples is
limited to ten. Both the discrete control and the comparison of the time
fit against the spatial fit passed on all 32 cases.

[1366 pixel view](screens/receipt-1366.png) · [480 pixel view](screens/receipt-480.png)

## Repeat on four private workspaces

Use the three Git copies from the [opening exercise](overview-handoff.md)
and the retained profile at 2ef6603ae from the coverage check. The latter
is a local research snapshot of d323f3db9 with existing products.
Open the matching project as owner. Run [the browser check](../overview_replay_check.py)
with the signed-in Playwright page, project folder and a screenshot
directory. Put the installed candidate's tu launcher on PATH for the
same profile. The observer compares each response to the corresponding
CLI JSON with and without `--include-final` before testing refusals.
Use the receipt path relative to the Git root.

| Copy | Receipt | Validation check | Including final |
| --- | --- | --- | --- |
| c6c5569f5c | equal-duration-replay.json | Final omitted, six steps missing | Both unchecked, seven steps missing |
| 180a8caf47 | Manual commands only | No implicit check | No implicit check |
| 483f39f8c6 | Embedded in HANDOFF.md | Final omitted, six steps missing | Both unchecked, seven steps missing |
| 2ef6603ae | equal-duration-replay.json | One match, final omitted | Seven matches, zero steps to build |

The checks agreed on coverage, plan counts, input fingerprint, file
hashes, producing runs and assessments. The browser sent one resume
request per deliberate check and none to assess, save, request or
approve a build. Expanding the report, choosing a file and inspecting
examples used no extra resume request. A double press while busy
made one request. Enter and Space operated the controls. The result
fit both widths. No new measurements were generated.

## Negative cases

Before implementation the check failed at the missing chooser.
Changing a validation digest in memory gave Validation different and
Final matched. A test fixture initially attempted to produce a
validation-only receipt by removing the final citations. The replay
correctly refused the changed input fingerprint. Keep that refusal.
The actual validation-only receipt from the following command showed
Final undeclared even with full scope selected.

```bash
tu evidence projects/surrogate-lab --validation steps/equal-duration-validation
```

A JSON object with no receipt was refused. Oversized input
never reached the workspace. Selecting the original again restored a
full match. A separate receipt can describe a different comparison
within this project. Check its targets before relying on it.

Development checks passed 32 replay, 45 service, 23 HTTP and ten
Python interface tests. An earlier service process exited with status
143 during test_shapes and no assertion failure. Its cause is unknown.
The full rerun passed. The original Benchmarks coverage and Overview
browser checks passed after sharing the objective display. These are
automated observations. Independent interactive use remains unmeasured.
