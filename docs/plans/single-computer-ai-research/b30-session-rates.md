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

## Verified on December 29, 2026

At 2a849290 the new tests failed on the missing option. At 84bdb32d
a private PostgreSQL 16 project (b7100d89) recomputed all 27 rates
from work counts and elapsed seconds in the original three JSON
files. A dataset command grouped consecutive triples by round.
A benchmark emitted one reading per subject, round and workload.
Each of the nine original runs per workload contributed exactly once.
This replays measurements with Python 3.12.3 on CPU. The original GPU
workloads and hardware measurements are unchanged.

| Candidate Tuldok | Ratio to direct | Rounds below 0.90 | Ratio to DVC | Rounds below 0.90 |
|---|---:|---|---:|---|
| [Plume windows](b7-transport.json) | 0.971530 | 2 | 0.907404 | none |
| [Character images](b8-images.json) | 1.006008 | none | 1.007571 | none |
| [Decoder tokens](b9-decoder.json) | 0.996209 | none | 0.990563 | none |

Each CLI JSON report matched v1. All 18 ratios and six median ratios
agreed with independent calculations within 1e-12, including each
original direct comparison. The plume comparison against direct
passed the median efficiency criterion but round two reached just
0.827863. The three paired rounds give little evidence about future
variation. Ratios near one provide no compelling performance ranking.

The first version of the private analysis script unpacked the extra
benchmark input argument incorrectly. After fixing it, all four
products verified. The six comparisons preserved the original reports
when omitting the rate block and left the run list unchanged. Replanning
required no builds. See the retained session-rates-2026-12-29 bundle
and its verification script for all reports and the failure log.

The session, uncertainty, tradeoff, margin and seed suites passed
50 tests in 228.570 seconds in an isolated CPU environment. After
clarifying the text, all five session tests passed again and the six
comparisons reproduced. From the repository with root and tests on
PYTHONPATH and a disposable TULDOK_DATABASE_URL, run

```sh
python -m unittest test_tuldok_session_rates test_tuldok_project_uncertainty \
  test_tuldok_tradeoff test_tuldok_paired_margins test_tuldok_seed_pairs
```

The expected count guards against a whole missing session.
It cannot identify an incorrectly labeled round or detect workloads
that were never recorded by either producer. Verify the workload,
round assignments and warmup policy before interpreting a comparison.
