# B30 · Check a throughput floor on observed timing sessions

The original GPU benchmark scripts compute a ratio of median training
rates. Project uncertainty at 2a849290 reports the mean paired
difference and its interval. That interval cannot decide the same
question. Expose a separate descriptive comparison for declared rates
without changing default reports, the unit of inference or the interval.

Use the existing session unit and verified benchmark pair. Require
an explicit positive floor and the number of expected sessions. Hide
the median decision if any observation is missing or if both sides
omitted an entire session. Even then report complete observed session
misses. A single observed miss refutes universal compliance. Require
positive readings and higher-is-better direction. Separate inclusive
efficiency from strict speed and report the worst sessions first.
Never imply a guarantee for future work or time to a research result.

Recheck every rate from the 27 B7–B9 trial records against published
ratios, session indices below 90% and median decisions. Require
absolute error below 1e-12 and exact labels on each comparison. Test
a case where the median of ratios passes but the ratio of medians
fails, equality, dropped or partial sessions, repeated readings, bad
directions, numeric extremes and a limited display. Exercise both
CLI and Python against committed benchmark results on isolated
PostgreSQL. Require no additional runs and identical original reports
when the option is absent. No GPU training or new hardware claim.
