# W32 · Which contributions explain the change in error?

The plume field audit needed an external join to account for the
difference between two models. Extend paired uncertainty to verify
a declared total against two to eight component metrics. Require the
same measurements in the same runs, finite and present on both sides,
and check addition on every reading before any averaging. Averages
alone can conceal offsetting mistakes. Keep the existing resource
caps across all selected measurements.

Return paired estimates, per-seed changes and intervals for each
contribution with the original weighting and independent unit. Preserve
existing output for calls without a breakdown. Warn about multiple
comparisons and avoid causal language. Verify signed cancellation,
unequal readings per case, missing and incorrect components, limit
behavior and interval availability. Compare the CLI and Python API
on a real built project. Check W31 against separate calculations and
verify zero additional runs. Keep the change in paired capture and
analysis, v1, CLI, tests and documentation.

## Diagnostic cost check

Use the completed 12-seed project for a warm local CLI comparison.
Request sharp_field and all three contributions for raw versus both
JEPA readouts. Compare one invocation against four separate paired
reports on the same checkout, machine, storage and database. Capture
JSON for both. Verify equal estimates, intervals and all seed changes,
plus byte-identical run inventories before and after. Keep the same
paired t setting and one CPU thread per invocation. Discard one
warmup per method. Alternate which method runs first over four pairs.
Require a median paired wall time reduction of at least 20%. Count
process startup and verified capture. The separate reports do not
check additivity. Do not infer human time savings or an advantage over
other tools from this measurement.

## Result on December 28, 2026

On W31 project 8f8e7f9 the CLI at a1ef1bf4 compared four pairs of
conditions across six outcomes. The 24 reports covered both separate
fits and readouts sharing the same fit. Independent calculations from
the 294,912 raw measurements checked the 1,152 per-seed changes and
all 96 intervals to 1e-9. The primary change was −1.527 points. A
+2.199 point contrast contribution went against the overall benefit.
The run inventory was identical before and after the reports.

The cost check at 4e53aa66 used Python 3.12.3 and a local PostgreSQL
16 database on Linux. The combined command took 1.378, 1.492, 1.420
and 1.468 seconds. Four separate commands took 5.677, 5.785, 5.746
and 5.870 seconds. Median paired reduction was 75.1%, exceeding the
20% criterion. Estimates, intervals, examples and issues agreed
exactly. Both methods used warm files and other CPU tests were active.
The private jepa-scale-2026-12-28 archive includes timing.py, timing.json,
audit.py and the input and output records.

The paired, factorial, seed, tradeoff and v1 suites passed 62 tests.
Seven focused tests passed after adding two checks for condition
changes and cancellation at large absolute scales. For the live
study see [the scale experiment](https://github.com/MrScripty/Tuldok/pull/423).
