# W75 · Did the time saving depend on which clock we used?

## Before changing the reader

At 99422ccf a cost ceiling compares one metric on paired sessions.
The [steering study](https://github.com/MrScripty/Tuldok/pull/764)
timed the same blocks on two clocks. Its endpoint sums per-controller
medians over six repetitions. Averaging all repetitions, considering
144 independent sessions or joining two separate reports would change
the question or lose evidence about which readings were paired.

Extend the existing uncertainty command and Python function. With
a cost ceiling, allow the researcher to request a second, calling
thread CPU duration, specify the expected repeat count and identify
the session and repeat groups. Check all four series against one
verified capture. Require the same workload across sessions. For each
session sum the case medians for each side and clock. Report both
cost decisions and show the largest changes in the gap between
elapsed and thread medians. Keep the session as the independent
unit. Do not infer a cause or automatically discard interruptions.

Verify with a private CPU project and two independent copies of the
recorded timings, 24 controllers and six orders per copy. Compare
the baseline and each candidate within each copy separately.
Require the four elapsed and four thread results to match the original
totals within one nanosecond, all eight decisions to match at 0.95,
and the same controller and raw observation as independent arithmetic
for the largest discrepancies. Repeat from the CLI and API without
rebuilding, keep run identities and test refusals. Include the cost of
locating and verifying the readings. Compare against two ordinary
metric requests as a control for the cost of retrieval alone.
No competitive claim against external tools or general timing claim.

Check missing labels, mixed units, zero or invalid times, drift across
clocks, missing cases, partial or reused rounds, missing sessions,
mismatched revisions and limits. Require backwards compatibility of
the existing session comparisons. Use Python 3.12, PostgreSQL 16,
four logical CPUs, a 4 GiB cap, no swap and hidden CUDA devices.
